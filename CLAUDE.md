# CLAUDE.md — Dayroll

Dayroll (formerly PhotoSweep) is one local app, in `app/`, with two tools picked on its home screen:
- **Event Sorter:** fixes the dates and order of photos and videos from one event and writes them into one flat, sorted output folder.
- **PhotoSweep:** swipe photos into keep / delete / maybe, plus Dedupe Mode. It was a single HTML file and is now rebuilt inside the app. Never call it "Swipe Sweep".

Docs: `docs/event-sorter/` and `docs/photosweep/`. The docs hold firm decisions. Read the relevant ones before changing code, and update them when the code changes. If something conflicts with a prompt, the docs win.

## Rules that always apply

- Never modify, rename or delete the user's original photos or videos. Output is copies only. `exiftool -overwrite_original` only on files inside an output folder.
- The only moves of originals allowed are the ones the user chose: Event Sorter moves stamped originals into `originals-replaced/` inside the event folder, and only after every copy is verified. PhotoSweep moves files into `keep/`, `delete/` or `maybe/`. Nothing is ever deleted; the user empties those folders.
- Test on sample or copied files only.
- No cloud, no uploads, no cloud AI, no face recognition, no analytics. The only network use is the one-time AI model download the user approved after seeing its size.
- No database. State = real files (output folder, `manifest.csv`, one JSON session file per event).
- Frontend is plain HTML/CSS/JS, no npm or build step, no assets loaded from the internet. Server binds to `127.0.0.1` only. The one exception: while the user has switched on "Allow my phone" on the home screen, it also answers on the laptop's private Wi-Fi address, only to phones that entered the 6-digit pairing code (see `app/eventsorter/phone.py`). It is off at every start.
- Output is one flat folder, no sub-folders. Groups are for review only.
- Default timezone Asia/Kuala_Lumpur (+08:00); write the offset into files. Video dates are stored in UTC.
- Never install system software (exiftool, ffmpeg, Python) without asking first.
- Photos and output folders live outside this repository; never commit them.

## Running

- App: `cd app`, then `start.bat` (Windows) or `.venv\Scripts\python.exe run.py`. Opens `http://127.0.0.1:8765` (or a free port).
- Tests: `cd app`, then `.venv\Scripts\python.exe -m pytest` (add `--cov=eventsorter` for coverage).

## Working style

- Ask before guessing on anything that changes behavior.
- Build in small milestones and show each one before continuing.
- After a milestone, list judgment calls the docs don't cover.
- Don't add features that aren't in the docs without asking.
- Always tell the user clearly how to run what you built.
