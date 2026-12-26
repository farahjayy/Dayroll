<div align="center">

# 📸 Dayroll

**Put a day's camera roll back in order, on your own laptop.**

Fix the dates WhatsApp strips. Sort an event's photos into the order it really happened.<br>
Swipe through the rest. Nothing is uploaded. Nothing is deleted.

![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Runs locally](https://img.shields.io/badge/runs-100%25%20local-2E7D32)
![No cloud](https://img.shields.io/badge/cloud-none-lightgrey)
![Tests](https://img.shields.io/badge/tests-121%20passing-brightgreen)

</div>

---

## The problem

You come home from an event with 200 photos from five phones. Half arrived through WhatsApp, so they've lost their real dates and show up in a random order. Your gallery shows the cake before the guests arrived.

**Dayroll fixes that.** It groups the photos, lets you decide when each group happened, and writes clean, correctly dated copies into one tidy folder.

```text
BEFORE                                  AFTER  ("outing mokkys - Dayroll")
IMG-20261214-WA0529.jpg   (no date)     20261214_100000_outing_001.jpg   10:00 +08:00
IMG-20261214-WA0112.jpg   (no date)     20261214_100912_outing_002.jpg   10:09 +08:00
IMG_4471.jpeg             (wrong day)   20261214_101830_outing_003.jpg   10:18 +08:00
...                                     manifest.csv   (what became what)
```

## Two tools, one home screen

### 🗂️ Event Sorter
Turns one event's photos and videos into one flat, correctly ordered folder.

- **Groups for you**: by what's in the photo (food, group shots, selfies, cafes), by visual similarity, or by date.
- **You set the time slots**: give each group a date, start and end time, drag the cards into order, and move photos between groups. Photos with no real date are spread evenly inside the slot.
- **Writes copies, never touches originals**: dates and a `+08:00` offset are written into the copies, named `YYYYMMDD_HHMMSS_event_001…`.
- **Checks before moving anything**: only after every copy is verified do the originals move into `originals-replaced/`.
- **Works from your phone too**: switch on *Allow my phone*, enter a 6-digit code, and both devices stay in sync.

### 👆 PhotoSweep
A quick way through the pile that's left.

- **Swipe** each photo into **keep**, **delete** or **maybe**.
- **Dedupe Mode** finds copies across folders.
- **Nothing is ever deleted.** `delete/` is just a folder, and you empty it yourself.

## Private by design

| | |
|---|---|
| 🏠 **Local only** | The app listens on `127.0.0.1`. The only exception is the phone switch, which is off at every start and needs a pairing code. |
| 🚫 **No cloud, no uploads, no analytics** | No accounts, no face recognition, no cloud AI. |
| 🧠 **Offline AI** | Sorting by content uses a small CLIP model (about 156 MB) that you download once, with a size prompt first. After that it runs on your machine. |
| 🛡️ **Originals are safe** | Output is always copies. Nothing is overwritten outside an output folder. |
| 📁 **No database** | Your data is plain files: the output folder, `manifest.csv`, and one JSON file per event. |

## Quick start

> **First time on a computer**
> 1. Install Python 3.12, [uv](https://docs.astral.sh/uv/), [exiftool](https://exiftool.org) and (optional, for video thumbnails) ffmpeg.
> 2. `git clone https://github.com/farahjayy/Dayroll.git`
> 3. Open the `app` folder and double-click **`setup.bat`** once (needs internet).
>
> **Every time after that**
> Double-click **`start.bat`** (Windows) or `start.command` (macOS). Your browser opens Dayroll. Keep the terminal window open while you use it, and close it to stop.

From a terminal: `cd app`, then `.venv\Scripts\python.exe run.py` (Windows) or `.venv/bin/python run.py` (macOS).

Your events, sessions and the AI model are kept outside the project, in `%LOCALAPPDATA%\Dayroll`, so a new computer starts clean.

<details>
<summary>Using Claude Code? Paste this instead</summary>

> Clone https://github.com/farahjayy/Dayroll.git, set up the app in `app/` (`uv venv --python 3.12 .venv`, then install `requirements.txt`) and start it.

</details>

## What's inside

```text
app/
├── run.py  start.bat  setup.bat    launch and one-time setup
├── eventsorter/                    scanner, grouping, AI (CLIP), stamper, phone access
├── static/                         plain HTML / CSS / JS, no build step
└── tests/                          121 tests, about 90% coverage
docs/
├── event-sorter/                   concept, technical doc, decisions, how-to, UI spec
└── photosweep/                     concept, technical doc, decisions, how-to
```

Built with Python, FastAPI and plain JavaScript. There is no npm, no bundler and no assets loaded from the internet.

## Tests

`cd app`, then `.venv\Scripts\python.exe -m pytest` (add `--cov=eventsorter` for coverage).

## Docs

The design decisions live in [`docs/event-sorter/`](docs/event-sorter/) and [`docs/photosweep/`](docs/photosweep/). Project rules for Claude Code are in [`CLAUDE.md`](CLAUDE.md).

*Dayroll was formerly called PhotoSweep.*
