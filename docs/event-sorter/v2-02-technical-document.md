# Technical Document v2 — Dayroll Event Sorter

## Platform

A local Python app with a browser interface.

- Python 3.11+, **FastAPI + uvicorn**, bound to `127.0.0.1` only. The single exception is phone access (see "Phone access over Wi-Fi" below), which the user switches on and which is off at every start
- Frontend: plain HTML, CSS and vanilla JavaScript served by the app. **No npm, no bundler, no build step.**
- Start with one command (`python run.py`) and also a double-click launcher (`start.bat` for Windows, `start.command` for macOS). It opens the default browser at the local address.
- Works in any modern browser (Chrome/Edge recommended). The old File System Access API limits no longer apply, because Python reads and writes the files.

This replaces the "single HTML file" rule. PhotoSweep has been rebuilt inside the same app (`#/sweep`, see `docs/photosweep/02-technical-document.md`) and the old `photosweep.html` is retired. The app opens on a short loading screen, then a home screen where the user picks **Event Sorter** or **PhotoSweep**. See `v2-03-decisions-log.md`.

**App data folder** (caches, AI model, session files; never the repo, never the photo folders): `%LOCALAPPDATA%\Dayroll` on Windows, `~/Library/Application Support/Dayroll` on macOS. The environment variable `DAYROLL_DATA_DIR` overrides it (the tests use this).

## External Tools

| Tool | Needed for | If missing |
|---|---|---|
| **exiftool** | Writing date/time/timezone into photos and videos | Required. Detect at startup; show OS-specific install help; do not continue without it |
| **ffmpeg** | Video thumbnails | Optional. Show a placeholder card for videos |

Claude Code must not install system software without asking the user first.

## Python Dependencies (as built)

- `fastapi`, `uvicorn` (server); `tzdata` (timezone data, needed on Windows)
- `pillow`, `pillow-heif` (thumbnails, HEIC reading)
- `numpy` (perceptual hash, clustering and similarity are written with numpy; no `imagehash` or `scikit-learn`)
- `onnxruntime` + `tokenizers` for the CLIP model (chosen over PyTorch: far smaller install)
- `pytest`, `pytest-cov`, `httpx` for tests
- Everything pinned in `app/requirements.txt`, installed in a virtual environment (`app/.venv`, Python 3.12)
- `tkinter` (part of Python) opens the native folder picker, in a separate process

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
- Model: CLIP ViT-B/32, quantized ONNX build (`Xenova/clip-vit-base-patch32`, pinned revision `6b7c5237`). Files: `vision_model_quantized.onnx`, `text_model_quantized.onnx`, `tokenizer.json`, **155,845,627 bytes (≈ 156 MB) in total**. The full-precision build would be ≈ 580 MB.
- Downloaded once, only after the user confirms a dialog that shows the exact size. Each file is checked against its pinned checksum; a failed or partial download leaves nothing behind. Stored in the app data folder under `models/`.
- CLIP image embeddings on CPU in batches, with progress shown in the UI (the page polls the job every 350 ms).
- Cached by SHA-1 so re-opening the same event is instant.
- **Without the model** (not downloaded yet), "look-alike moments" and "existing dates" still work. Look-alike sorting then uses a simpler vector: colour histogram + a 16×16 grey layout. "What's in them" needs the model.
- Target: smooth for 500–1000 photos on an ordinary laptop (a few minutes at most), with honest progress.

### 4. Grouping
The user picks one of three sort methods after choosing the folder:
- **Look-alike moments** (default): average-linkage clustering on cosine similarity. A lone photo joins the nearest group if it is almost close enough; otherwise it goes to "Odds & ends". Without the AI model groups are named "Moment 1, 2…" in time order; with it, by their most likely label.
- **What's in them**: one group per label (below).
- **Existing dates**: files in time order, split where there is a gap of more than 30 minutes; files with weak dates go to "Unsure times".

- **Duplicates:** same SHA-1 = exact duplicate. Near-duplicates = perceptual hash (dHash) distance small **and** vector cosine similarity ≥ 0.95. With the AI model the vector is the CLIP embedding (dHash ≤ 10); without it, the colour-and-layout vector (dHash ≤ 6). The vector check matters because dHash only sees brightness patterns, not colour. Shown as a "Possible duplicates" card with side-by-side compare. The user may mark photos **leave out** (not copied to output). Nothing is ever deleted.
- **Labels:** zero-shot CLIP text prompts, e.g. food & drinks, selfies, group photo, cafe/restaurant interior, scenery/outdoor, street/travel, pets/animals, night/lights/stage, screenshot, poster/text/document, other. Below a confidence threshold → "Other".
- **Clusters:** within a label, split further if embeddings are clearly different scenes, or if reliable (EXIF) times show a big gap. Name groups "Food", "Food 2" etc.
- The AI is a suggestion. The user can always rename, merge, split, and move anything. The label list and thresholds live in one config file (`app/eventsorter/grouping.json`), not scattered in code.

### 5. Session (autosave)
- One plain JSON file per event in the app's data folder (`sessions/<event-id>.json`, id = event slug + 6 random hex characters): event settings, files with their old dates and date confidence, groups (name, colour, file order, time slot), left-out photos, duplicates, status (`scanning` → `review` → `stamped`) and the stamp result.
- Written atomically (temporary file, then rename) a moment after every change. Undo/redo history lives in the page only. This is a real file the user can see and delete; it is not a database. See decisions log.

### 6. Timestamp Calculation
- Every group has its own **time slot**: date, start time, end time. A slot whose end is earlier than its start runs past midnight.
- When the scan finishes, the event's rough date and start/end are split into back-to-back default slots, sized by how many photos each group has. Each slot starts one second after the previous one ends. "Fit times to card order" on the board re-does this for the current card order.
- Groups are written in slot order. Inside a slot, photos are evenly spaced from start to end inclusive, in the user's order, rounded to whole seconds (half rounds up). One photo → start time.
- Every timestamp must be unique and at least 1 second apart. If a slot is too short for its photos, the preview names that group and asks for a longer slot. Overlapping slots give a warning; two files at the exact same second are an error. Never silently overlap.
- Default timezone `Asia/Kuala_Lumpur` (+08:00), editable per event. Proper timezone handling (`zoneinfo`), not a hard-coded offset.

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
1. Read back every written file and compare date, time and offset with what was intended. If a photo's EXIF can't be read back (some PNG/WebP), it is listed as "date stored in file time only".
2. Re-check every original (size, modified time, SHA-1) to prove nothing changed.
3. Write `manifest.csv` (UTF-8 with BOM so Excel opens it: original path, new name, new local time, offset, group label, notes).
4. Only when all of the above pass: **move the originals** into `originals-replaced/` inside the event folder, keeping any sub-folder paths, never overwriting (a clash gets " (2)"). Left-out photos stay where they are. Nothing is ever deleted.

### 8. Output
- `<folder name> - Dayroll`, created **next to** the chosen photo folder, containing only files plus `manifest.csv`. **No sub-folders.**
- Never overwrite an existing output folder. If the name is taken, the next free name is used (`… - Dayroll 2`, `… - Dayroll 3`) and shown in the preview.
- "Undo" for the whole run = delete the output folder and move the files back out of `originals-replaced/`.

## API (as built)

All routes are on `127.0.0.1`. Requests from this computer with any other `Host` header are refused (DNS-rebinding guard), and every request that changes something must carry the header `X-Dayroll: 1` (a web page on another site can't add it). Long jobs return a job id; the page polls `GET /api/jobs/{id}` for progress (simpler than server-sent events and works the same).

- General: `GET /api/status`, `POST /api/pick-folder`, `POST /api/folder-summary`, `GET /api/jobs/{id}`, `POST /api/model/download`, `GET /thumbs/{sha1}.jpg`
- Event Sorter: `GET|POST /api/events`, `GET /api/events/{id}`, `PUT /api/events/{id}/board`, `POST /api/events/{id}/preview`, `POST /api/events/{id}/stamp`, `POST /api/events/{id}/open`, `GET /api/events/{id}/files/{file id}`
- PhotoSweep: `POST /api/sweep/open`, `GET /api/sweep/{id}/media/{index}`, `POST /api/sweep/{id}/move|undo|open-folder`, `POST /api/dedupe/scan`, `POST /api/dedupe/{id}/confirm`, `GET /api/dedupe/{id}/view/{item}`

The browser never sends a file path to read or write: it sends ids, and the server looks the path up in its own session. Ids are checked against strict patterns.

## Repository Layout

```
Dayroll/
├── README.md                  index of everything below
├── CLAUDE.md                  rules Claude Code reads every session
├── docs/
│   ├── photosweep/            PhotoSweep docs 01–04
│   └── event-sorter/          Event Sorter docs v2-01 … v2-05
├── app/                       the Dayroll app (both tools)
│   ├── run.py  start.bat  start.command  requirements.txt  pytest.ini
│   ├── eventsorter/           scanner, dates, thumbs, features, clip, grouping, timeline,
│   │                          stamper, events, sweep (PhotoSweep), server; grouping.json
│   ├── static/                index.html, css/, js/, img/
│   └── tests/
└── .gitignore                 ignores .venv, caches, sessions, any photos/output
```
User photos and output folders live **outside** this repository.

## Testing

- Unit tests: filename date parsing, timestamp spreading (1 photo, 2 photos, window too short, multi-day), default slots never sharing a second, UTC conversion for video, name generation, grouping and duplicates, PhotoSweep moves/undo/dedupe, the server's host and header guards.
- exiftool round-trip test on generated sample images (JPG, PNG, HEIC) and one short sample video.
- Synthetic photos and videos are generated by the tests themselves (`app/tests/conftest.py`). Never commit real photos.
- Run with `cd app` then `.venv\Scripts\python.exe -m pytest` (add `--cov=eventsorter` for coverage).
- Final manual test on a real event of ~100 photos, checked in the phone gallery.

## Known Limits

- iPhone/iPad Photos library cannot be edited in place; export originals first.
- Galleries can cache old dates; after copying fixed files to the phone, remove old copies and trigger a rescan.
- Google Photos: re-uploading creates duplicates; delete the old ones.
- AI grouping is not perfect; that is why review is built in.

## Phone access over Wi-Fi

Lets the user drive Dayroll from a phone on the same home Wi-Fi. Photos stay on the laptop; the phone is only a second screen. Code: `app/eventsorter/phone.py`, the guard in `server.py`, `WifiListener` in `run.py`.

- **Switch:** "Allow my phone" on the laptop's home screen (`POST /api/phone/enable` / `disable`). Only then does a second server start on the laptop's private Wi-Fi address, same port. Switching off stops it and forgets every paired phone. State is in memory only, so it is off at every start.
- **Pairing:** a random 6-digit code is shown on the laptop. The phone enters it on `/` (the pairing page, `static/pair.html`) and gets an HttpOnly, SameSite=Strict cookie. Five wrong codes make a new code and lock pairing for 30 seconds.
- **Who is accepted:** the phone's address and the `Host` header must both be private-network IP addresses (no names, so DNS rebinding can't work). Change requests still need `X-Dayroll: 1`.
- **Laptop only:** the folder dialog, "open folder" buttons, the model download and the phone switch itself (including reading the code) are refused from a phone. On a phone the "Choose folder" button is hidden; paste or type the folder path instead.
- **Not encrypted:** plain http on the home network. Use it only on Wi-Fi you trust, not on public Wi-Fi.
- **Windows Firewall** asks once the first time; choose "Private networks".
- **Not built yet:** sending photos from the phone to the laptop.

### Keeping two devices in step

Each event has a `revision` number that goes up by one on every real board change (saving an unchanged board changes nothing). A board save carries the revision it was built on; if the event has moved on, the server refuses with 409 and the current revision, instead of silently overwriting the other device's work. An open board asks `GET /api/events/{id}/revision` every ~2.5 s (paused while the tab is hidden) and loads the newer board when the revision moved, but never while this device has unsaved changes or the user is typing in a field; undo history starts fresh after such a load. If both devices edit at once, the first save wins: the other device is told so and loads that version. The home screen's "Pick up where you left off" list refreshes every 4 s the same way. PhotoSweep sessions are not synced yet.

