# Decisions Log v2 — Dayroll Event Sorter

Continues `03-decisions-log.md` (v1). Where v2 changes a v1 decision, the change is marked here. The v1 log stays valid for Swipe Sweep.

## What happened to the v1 decisions

| v1 decision | In v2 |
|---|---|
| No mobile app | **Kept.** Phone ↔ laptop transfer stays manual. |
| Single HTML file, no server, no install | **Changed for Event Sorter only.** It needs exiftool, an AI model and real file access, so it is a local Python app. Swipe Sweep stays a single HTML file, untouched. |
| Chrome/Edge only | **Relaxed.** Python does the file work, so any modern browser works. Chrome/Edge still recommended. |
| Instant move per swipe | **Not applicable** to Event Sorter, which works on copies and previews first. Still true for Swipe Sweep. |
| No auto-delete | **Kept, stronger.** Event Sorter never deletes anything. "Leave out" only means "don't copy to output". |
| Batch size 200 | Not applicable (Event Sorter processes one event at a time). |
| HEIC handled outside the app | **Changed.** Event Sorter reads HEIC for thumbnails and can stamp it. Originals are never converted. |
| No database / localStorage / cloud sync | **Kept.** One plain JSON session file is used for autosave (see below). |
| No AI duplicate detection | **Changed.** Local AI is allowed for grouping and duplicates. Still no cloud AI, no face recognition. |
| Ctrl+Z | Kept; also used for undo/redo on the review board. |

## New v2 decisions

- **Final result is one flat folder, sorted.** Groups are a working aid only and never become folders in the output. *Why:* the user wants to see photos in one stream in the right order, the way they happened.
- **Output is copies; originals are never touched.** Verified by re-checking originals after the run. *Why:* date-rewriting is hard to reverse, and trust matters more than saving disk space.
- **Local AI only.** The model is downloaded once (user approves first), then everything runs offline. *Why:* these are private photos of friends.
- **Claude Code builds and runs this on the user's laptop.** *Why:* it needs the real folders, exiftool, and a local model.
- **Timezone default Asia/Kuala_Lumpur (+08:00), written into the files.** *Why:* without an offset some galleries shift photos by hours.
- **Write both EXIF time and file dates.** *Why:* different galleries and explorers read different fields.
- **Timestamps are spread evenly in the user's order, at least 1 second apart.** *Why:* simple, predictable, and keeps the user's order everywhere. Per-group time blocks come later.
- **File names are sortable (`YYYYMMDD_HHMMSS_event_NNN`).** *Why:* some apps sort by name only.
- **Date confidence is shown per photo** (EXIF / filename / file time). *Why:* WhatsApp file times are download times, and the user should know which dates are weak.
- **Session autosave in one JSON file.** An exception to "no data layer", accepted because it is a plain visible file, not a database, and only holds review progress. The output folder and manifest remain the real result.
- **No face recognition.** *Why:* privacy and scope.
- **Duplicates are flagged, never auto-removed.** The user chooses "leave out".
- **Docs are versioned with a `v2-` prefix** and the local folder is reorganized into `docs/v1-swipe-sorter` and `docs/v2-event-sorter`. *Why:* nothing old gets overwritten, and it's clear which docs apply to which tool.
- **The project is renamed from PhotoSweep to Dayroll.** *Why:* "PhotoSweep" only described swiping photos away; Dayroll describes the new main job (putting one day's roll of photos back in order) and fits the warm, cute look. The two tools inside keep their names: **Swipe Sweep** (v1) and **Event Sorter** (v2). Old v1 docs and `photosweep.html` keep the old name on purpose, as history, and are not edited.
- **UI is cute and warm** (cream paper, serif italic accents, colorful group cards), inspired by reference screenshots but with original wording and artwork. See `v2-05-ui-design-spec.md`.

## Open Questions for Claude Code to ask the user (before building)

1. Which operating system is the laptop (Windows or macOS)? Is Python 3.11+ installed?
2. Where do the photos live on the laptop right now, and where should output folders go?
3. OK to download the AI model once? (Show the size first.)
4. How important are videos in v2.0 (full support or placeholder cards)?
5. Is there an existing `CLAUDE.md` or other files in the project folder that must be kept?

## Decisions made with the user (after the first read-through)

- **Originals are moved, not deleted.** The Event Sorter writes redated copies into the output folder. After every copy is verified (dates read back, originals' hashes checked), the originals are **moved** into an `originals-replaced/` staging folder. The app never deletes anything; the user empties that folder manually. *Why:* the user wants a clean result with no duplicates, but a wrong date must stay recoverable. Same safety model as Swipe Sweep's `delete/`.
- **Videos are in scope for v2.0.** They are grouped, ordered, renamed and redated (UTC) like photos, tested on a real clip first.
- **Sort method is chosen after picking the folder:** by visual similarity (default), by content label (food, selfies, scenery...), or by existing date/time.
- **Swipe Sweep stays** as a side tool on the Dayroll home screen. Its files live in `swipe-sweep/` and its docs in `docs/swipe-sweep/`.
- **Python:** 3.14.2 and a 3.12 interpreter are installed; exiftool 13.70 and ffmpeg 9.0.2 are installed.
- **Output location:** next to the chosen photo folder, as `<folder name> - Dayroll` (never inside the project repo). Never overwrites an existing output folder.
- **AI runtime:** the lighter ONNX build of CLIP (`onnxruntime`), not full PyTorch. Exact download size is shown to the user before downloading.
- **Sort-method choice is a simple picker card**, not a chatbot. *Why:* a chatbot needs cloud AI (ruled out) or a multi-GB local language model.
- **Testing:** synthetic sample photos/videos during the build; the user supplies a real event folder (worked on as a copy) for the final end-to-end test.
