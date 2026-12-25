# Dayroll

Dayroll (formerly PhotoSweep) puts a day's camera roll back in order. It is one local app with two tools, picked on its home screen. Everything runs on your laptop and nothing is uploaded.

| Tool | What it does | Docs |
|---|---|---|
| **Event Sorter** | Groups an event's photos and videos. You give each group its time slot, and it writes correctly dated, renamed copies into one flat, sorted folder. It fixes the dates WhatsApp strips. | `docs/event-sorter/` |
| **PhotoSweep** | Swipe photos into keep / delete / maybe, or use Dedupe to find copies across folders. Nothing is deleted: `delete/` waits for you to empty it. | `docs/photosweep/` |

## Run it

1. Open the `app` folder and double-click `start.bat` (Windows) or `start.command` (macOS).
2. Your browser opens Dayroll. Keep the terminal window open while you use it; close it to stop.

From a terminal: `cd app`, then `.venv\Scripts\python.exe run.py` (Windows) or `.venv/bin/python run.py` (macOS).

## Needs

- Python 3.11+ with the packages in `app/requirements.txt`, in `app/.venv`
- [exiftool](https://exiftool.org) (required by Event Sorter to write dates) and ffmpeg (optional, for video thumbnails)
- Optional: the AI model (≈ 156 MB, downloaded once from inside the app after you confirm) for sorting by what's in the photos

## Tests

`cd app`, then `.venv\Scripts\python.exe -m pytest`.

Project rules for Claude Code are in `CLAUDE.md`.
