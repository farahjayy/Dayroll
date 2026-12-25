# Decisions Log v2 — Dayroll Event Sorter

Continues `docs/photosweep/03-decisions-log.md` (v1). Where v2 changes a v1 decision, the change is marked here. The v1 log, with its own "Rebuild inside Dayroll" section, stays valid for PhotoSweep.

## What happened to the v1 decisions

| v1 decision | In v2 |
|---|---|
| No mobile app | **Kept.** Phone ↔ laptop transfer stays manual. |
| Single HTML file, no server, no install | **Changed.** The Event Sorter needs exiftool, an AI model and real file access, so Dayroll is a local Python app. PhotoSweep was later rebuilt inside the same app (the user wants one app with both tools). |
| Chrome/Edge only | **Relaxed.** Python does the file work, so any modern browser works. Chrome/Edge still recommended. |
| Instant move per swipe | **Not applicable** to Event Sorter, which works on copies and previews first. Still true for PhotoSweep. |
| No auto-delete | **Kept, stronger.** Event Sorter never deletes anything. "Leave out" only means "don't copy to output". Originals are moved to `originals-replaced/`, never deleted. |
| Batch size 200 | Not applicable (Event Sorter processes one event at a time). |
| HEIC handled outside the app | **Changed.** Event Sorter reads HEIC for thumbnails and can stamp it. Originals are never converted. |
| No database / localStorage / cloud sync | **Kept.** One plain JSON session file is used for autosave (see below). |
| No AI duplicate detection | **Changed.** Local AI is allowed for grouping and duplicates. Still no cloud AI, no face recognition. |
| Ctrl+Z | Kept; also used for undo/redo on the review board. |

## New v2 decisions

- **Final result is one flat folder, sorted.** Groups are a working aid only and never become folders in the output. *Why:* the user wants to see photos in one stream in the right order, the way they happened.
- **Output is copies; originals are never modified.** Verified by re-checking originals after the run. *Why:* date-rewriting is hard to reverse, and trust matters more than saving disk space. (Later refined: after verification the originals are *moved* to `originals-replaced/`; see "Decisions made with the user".)
- **Local AI only.** The model is downloaded once (user approves first), then everything runs offline. *Why:* these are private photos of friends.
- **Claude Code builds and runs this on the user's laptop.** *Why:* it needs the real folders, exiftool, and a local model.
- **Timezone default Asia/Kuala_Lumpur (+08:00), written into the files.** *Why:* without an offset some galleries shift photos by hours.
- **Write both EXIF time and file dates.** *Why:* different galleries and explorers read different fields.
- **Timestamps are spread evenly in the user's order, at least 1 second apart.** *Why:* simple, predictable, and keeps the user's order everywhere. (Per-group time slots were later built; see "Decisions made with the user".)
- **File names are sortable (`YYYYMMDD_HHMMSS_event_NNN`).** *Why:* some apps sort by name only.
- **Date confidence is shown per photo** (EXIF / filename / file time). *Why:* WhatsApp file times are download times, and the user should know which dates are weak.
- **Session autosave in one JSON file.** An exception to "no data layer", accepted because it is a plain visible file, not a database, and only holds review progress. The output folder and manifest remain the real result.
- **No face recognition.** *Why:* privacy and scope.
- **Duplicates are flagged, never auto-removed.** The user chooses "leave out".
- **Docs are versioned with a `v2-` prefix** and live in `docs/photosweep/` and `docs/event-sorter/`. *Why:* it's clear which docs apply to which tool.
- **The project is renamed from PhotoSweep to Dayroll.** *Why:* "PhotoSweep" only described swiping photos away; Dayroll describes the new main job (putting one day's roll of photos back in order) and fits the warm, cute look. The two tools inside are **PhotoSweep** (the original swipe tool; it was briefly called "Swipe Sweep", a name the user dropped) and **Event Sorter**.
- **UI is cute and warm** (cream paper, serif italic accents, colorful group cards), inspired by reference screenshots but with original wording and artwork. See `v2-05-ui-design-spec.md`.

## Open Questions (asked and answered; answers are below)

1. Which operating system is the laptop (Windows or macOS)? Is Python 3.11+ installed? → Windows; Python 3.12 venv.
2. Where do the photos live on the laptop right now, and where should output folders go? → Output next to the photo folder; the real folder path comes later for the final test.
3. OK to download the AI model once? (Show the size first.) → Yes, after seeing the exact size.
4. How important are videos in v2.0 (full support or placeholder cards)? → Full support.
5. Is there an existing `CLAUDE.md` or other files in the project folder that must be kept? → Repo reorganized as Dayroll.

## Decisions made with the user (after the first read-through)

- **Originals are moved, not deleted.** The Event Sorter writes redated copies into the output folder. After every copy is verified (dates read back, originals' hashes checked), the originals are **moved** into an `originals-replaced/` staging folder. The app never deletes anything; the user empties that folder manually. *Why:* the user wants a clean result with no duplicates, but a wrong date must stay recoverable. Same safety model as PhotoSweep's `delete/`.
- **Videos are in scope for v2.0.** They are grouped, ordered, renamed and redated (UTC) like photos, tested on a real clip first.
- **Sort method is chosen after picking the folder:** by visual similarity (default), by content label (food, selfies, scenery...), or by existing date/time.
- **PhotoSweep is a tool inside Dayroll.** After a short loading screen, the home screen asks which tool to use: Event Sorter or PhotoSweep. PhotoSweep is rebuilt in the app with the same swiping and Dedupe Mode; `photosweep.html` is retired (kept in git history). Its docs are in `docs/photosweep/`. Its state is separate from the Event Sorter's.
- **Per-group time slots.** The user gives each group its own date, start and end, instead of one window per day. *Why:* the user knows roughly when each part of the day happened (cafe, then mall…). This replaces the "Add another day" idea: a multi-day trip simply uses different dates on different groups.
- **Python:** 3.14.2 and a 3.12 interpreter are installed; exiftool 13.70 and ffmpeg 9.0.2 are installed.
- **Output location:** next to the chosen photo folder, as `<folder name> - Dayroll` (never inside the project repo). Never overwrites an existing output folder.
- **AI runtime:** the lighter ONNX build of CLIP (`onnxruntime`), not full PyTorch. Exact download size is shown to the user before downloading.
- **Sort-method choice is a simple picker card**, not a chatbot. *Why:* a chatbot needs cloud AI (ruled out) or a multi-GB local language model.
- **Testing:** synthetic sample photos/videos during the build; the user supplies a real event folder (worked on as a copy) for the final end-to-end test.

## Judgment calls made during the build (not covered by earlier decisions)

Listed so the user can confirm or change them.

- **Output name taken → next free number** (`… - Dayroll 2`), shown in the preview, instead of asking for a new name.
- **Left-out photos stay in the event folder**; only stamped originals move to `originals-replaced/`.
- **Progress by polling** (`/api/jobs/{id}` every 350 ms) instead of server-sent events. Same result, less code.
- **Fonts:** no font files are bundled yet (that would mean a download). Headlines use Fraunces / Instrument Serif if installed, else Georgia; body uses Inter if installed, else Segoe UI / the system font.
- **Model:** the quantized CLIP build (≈ 156 MB) rather than full precision (≈ 580 MB). It is slightly less accurate and much smaller.
- **Without the model**, look-alike sorting uses colour + layout vectors, so the app works fully before the download, except "What's in them".
- **Duplicate check without the model** also requires matching colours, not only dHash. *Why:* dHash ignores colour, so different photos with the same layout were flagged.
- **Default slots** split the event's rough window by photo count, each slot starting 1 second after the previous one ends.
- **Undo/redo history** lives in the page, not the session file (the session holds the current board).
