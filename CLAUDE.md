# CLAUDE.md — Dayroll

Dayroll (formerly PhotoSweep) has two tools:
- **Swipe Sweep (v1, side feature):** single HTML file in `swipe-sweep/photosweep.html` (keep/delete/maybe + Dedupe Mode). Finished. Don't change it unless asked.
- **Event Sorter (v2):** local Python app in `app/`. Fixes the dates and order of photos from one event and writes them into one flat, sorted output folder.

Docs: `docs/swipe-sweep/` (v1) and `docs/event-sorter/` (v2). The docs hold firm decisions. Read the relevant ones before changing code, and update them when the code changes. If something conflicts with a prompt, the docs win.

## Rules that always apply

- Never modify, move, rename or delete the user's original photos or videos. Output is copies only. `exiftool -overwrite_original` only on files inside an output folder.
- Test on sample or copied files only.
- No cloud, no uploads, no cloud AI, no face recognition, no analytics. The only network use is the one-time AI model download the user approved.
- No database. State = real files (output folder, `manifest.csv`, one JSON session file per event).
- Frontend is plain HTML/CSS/JS, no npm or build step, no assets loaded from the internet. Server binds to `127.0.0.1` only.
- Output is one flat folder, no sub-folders. Groups are for review only.
- Default timezone Asia/Kuala_Lumpur (+08:00); write the offset into files. Video dates are stored in UTC.
- Never install system software (exiftool, ffmpeg, Python) without asking first.
- Photos and output folders live outside this repository; never commit them.

## Working style

- Ask before guessing on anything that changes behavior.
- Build in small milestones and show each one before continuing.
- After a milestone, list judgment calls the docs don't cover.
- Don't add features that aren't in the docs without asking.
- Always tell the user clearly how to run what you built.
