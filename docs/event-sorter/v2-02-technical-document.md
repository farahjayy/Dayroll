# Technical Document v2 — Dayroll Event Sorter

## Platform

A local Python app with a browser interface.

- Python 3.11+, **FastAPI + uvicorn**, bound to `127.0.0.1` only (never exposed to the network)
- Frontend: plain HTML, CSS and vanilla JavaScript served by the app. **No npm, no bundler, no build step.**
- Start with one command (`python run.py`) and also a double-click launcher (`start.bat` for Windows, `start.command` for macOS). It opens the default browser at the local address.
- Works in any modern browser (Chrome/Edge recommended). The old File System Access API limits no longer apply, because Python reads and writes the files.

This replaces the "single HTML file" rule **for the Event Sorter only**. The original `photosweep.html` (Swipe Sweep) is left untouched. See `v2-03-decisions-log.md`.

## External Tools

| Tool | Needed for | If missing |
|---|---|---|
| **exiftool** | Writing date/time/timezone into photos and videos | Required. Detect at startup; show OS-specific install help; do not continue without it |
| **ffmpeg** | Video thumbnails | Optional. Show a placeholder card for videos |

Claude Code must not install system software without asking the user first.

## Python Dependencies (suggested, keep to the lightest that works)

- `fastapi`, `uvicorn`
- `pillow`, `pillow-heif` (thumbnails, HEIC reading)
- `imagehash` (perceptual hash), `numpy`, `scikit-learn` (clustering)
- A CLIP image-text model for embeddings: `open_clip_torch` + `torch` (CPU), **or** `onnxruntime` if it gives a much smaller install. Claude Code should compare the two and ask the user before downloading anything over ~1 GB.
- `pytest` for tests
- Everything pinned in `requirements.txt`, installed in a virtual environment (`.venv`)

## Pipeline

### 1. Scanner
- List files in the chosen folder (non-recursive by default, optional "include sub-folders").
- Images: `.jpg .jpeg .png .webp .heic .heif`. Videos: `.mp4 .mov .m4v .3gp`. Ignore hidden/system files.
- For each file collect: name, size, SHA-1, pixel size, existing EXIF `DateTimeOriginal` (if any), date parsed from the file name, file modified time.
- Filename patterns to parse: WhatsApp `IMG-YYYYMMDD-WA0000`, `VID-YYYYMMDD-WA0000`; camera-style `IMG_YYYYMMDD_HHMMSS`, `PXL_YYYYMMDD_HHMMSS`, `YYYYMMDD_HHMMSS`, `Screenshot_YYYYMMDD-HHMMSS`.
- Record a **date confidence** per file: `exif` > `filename-with-time` > `filename-date-only` > `file-mtime`. Show this in the UI so the user knows which dates to distrust. WhatsApp and file times mean *received/downloaded*, not *taken*.

### 2. Thumbnails
- 512 px JPEG thumbnails cached in the app's own cache folder (never inside the user's photo folder).
- HEIC via `pillow-heif`. Video: first useful frame via ffmpeg.
- The UI only ever loads thumbnails, never full-size originals, except in a "zoom" view.

### 3. Embeddings
- CLIP image embeddings on CPU in batches, with a progress stream to the UI.
- Cached by SHA-1 so re-opening the same event is instant.
- Target: smooth for 500–1000 photos on an ordinary laptop (a few minutes at most), with honest progress and the ability to cancel.

### 4. Grouping
- **Duplicates:** same SHA-1 = exact duplicate. Near-duplicates = perceptual hash distance small **and** embedding cosine similarity very high. Shown as a "Duplicates" group with side-by-side compare. The user may mark photos **leave out** (not copied to output). Nothing is ever deleted.
- **Labels:** zero-shot CLIP text prompts, e.g. food & drinks, selfies, group photo, cafe/restaurant interior, scenery/outdoor, street/travel, pets/animals, night/lights/stage, screenshot, poster/text/document, other. Below a confidence threshold → "Other".
- **Clusters:** within a label, split further if embeddings are clearly different scenes, or if reliable (EXIF) times show a big gap. Name groups "Food", "Food 2" etc.
- The AI is a suggestion. The user can always rename, merge, split, and move anything. The label list and thresholds live in one config file, not scattered in code.

### 5. Session (autosave)
- One plain JSON file per event in the app's data folder (`sessions/<event-slug>.json`): event settings, groups, photo order, left-out photos, undo history length.
- Saved after every change. This is a real file the user can see and delete; it is not a database. See decisions log.

### 6. Timestamp Calculation
- Input: ordered list of photos for each day, and that day's date, start time, end time, timezone.
- One photo → start time. Several photos → evenly spaced from start to end inclusive, rounded to whole seconds.
- Every timestamp must be unique and at least 1 second apart. If the window is too short for that, show a warning and ask for a longer window; never silently overlap.
- Default timezone `Asia/Kuala_Lumpur` (+08:00), editable per event. Use proper timezone handling, not a hard-coded offset.

### 7. Stamper (writes the output)
Always works on **copies** in a new output folder. Never modifies an original.

**Photos** (via exiftool):
- `DateTimeOriginal`, `CreateDate`, `ModifyDate` = local time `YYYY:MM:DD HH:MM:SS`
- `OffsetTimeOriginal`, `OffsetTimeDigitized`, `OffsetTime` = `+08:00` (or the chosen offset)
- Also set `FileModifyDate` and, where the OS supports it, `FileCreateDate`, so galleries that fall back to the file date still agree.
- `-overwrite_original` is allowed **only** on files inside the output folder.

**Videos** (MP4/MOV):
- QuickTime dates (`CreateDate`, `ModifyDate`, `TrackCreateDate`, `TrackModifyDate`, `MediaCreateDate`, `MediaModifyDate`) are stored in **UTC**: local time minus the offset (e.g. 14:30 local at +08:00 is 06:30 UTC). Claude Code must test this on a sample video and read the value back to confirm the gallery interprets it correctly.
- Also set `FileModifyDate` / `FileCreateDate`.

**Formats that can't hold EXIF reliably** (some PNG/WebP/GIF): try EXIF/XMP, fall back to file dates, and list the file in the report as "date stored in file time only".

**File names:** `{YYYYMMDD}_{HHMMSS}_{event-slug}_{NNN}.{ext}` where `NNN` is the overall position in the event, zero-padded to fit the total. Sorting by name therefore matches sorting by time.

**Verification (required):**
1. Read back every written file and compare date, time and offset with what was intended.
2. Re-check every original (size, modified time, SHA-1) to prove nothing changed.
3. Write `manifest.csv` (original path, new name, new local time, offset, group label, notes) and a short report.

### 8. Output
- `<output root>/<event-slug>/` containing only files plus `manifest.csv`. **No sub-folders.**
- Never overwrite an existing output folder; ask for a new name.
- "Undo" for the whole run = delete the output folder (originals are untouched).

## Suggested API (Claude Code may adjust)

`POST /api/events` (create + scan), `GET /api/events/{id}`, `PATCH /api/events/{id}/groups`, `POST /api/events/{id}/preview`, `POST /api/events/{id}/stamp`, `GET /api/events/{id}/progress` (server-sent events), `GET /thumbs/{sha1}.jpg`. File paths coming from the browser must be validated to stay inside the chosen folders.

## Suggested Repository Layout

```
Dayroll/
├── README.md                  index of everything below
├── CLAUDE.md                  rules Claude Code reads every session
├── docs/
│   ├── v1-swipe-sorter/       the original docs 00–04, unchanged
│   └── v2-event-sorter/       the v2-00 … v2-05 docs
├── v1-swipe-sorter/
│   └── photosweep.html        original app, untouched
├── app/                       Event Sorter (Python + static UI)
│   ├── run.py  start.bat  start.command  requirements.txt
│   ├── eventsorter/           scanner, thumbs, embeddings, grouping, stamper, api
│   ├── static/                index.html, css, js, fonts
│   └── tests/
└── .gitignore                 ignores .venv, caches, sessions, any photos/output
```
User photos and output folders live **outside** this repository.

## Testing

- Unit tests: filename date parsing, timestamp spreading (1 photo, 2 photos, window too short, multi-day), UTC conversion for video, name generation.
- exiftool round-trip test on generated sample images and one short sample video.
- A tiny synthetic photo set in `app/tests/` for end-to-end tests. Never commit real photos.
- Final manual test on a real event of ~100 photos, checked in the phone gallery.

## Known Limits

- iPhone/iPad Photos library cannot be edited in place; export originals first.
- Galleries can cache old dates; after copying fixed files to the phone, remove old copies and trigger a rescan.
- Google Photos: re-uploading creates duplicates; delete the old ones.
- AI grouping is not perfect; that is why review is built in.
