<div align="center">

<img src="app/static/img/icon.svg" width="140" alt="Dayroll logo">

# Dayroll

**Your day, back in order.**<br>
A private, local app that fixes the dates and order of an event's photos and videos, and helps you swipe through the rest. Nothing is uploaded. Nothing is deleted.

<p>
  <img src="https://img.shields.io/badge/Tools-Event_Sorter_%2B_PhotoSweep-F2735B?style=for-the-badge" alt="Tools: Event Sorter and PhotoSweep">
  <img src="https://img.shields.io/badge/Privacy-100%25_local-5E8F6A?style=for-the-badge" alt="Privacy: 100% local">
  <img src="https://img.shields.io/badge/Tests-124_passing-2ea44f?style=for-the-badge" alt="Tests: 124 passing">
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12">
</p>

<br>

<sub>built with</sub>

<p>
  <img src="https://img.shields.io/badge/Python_3.12-3776ab?style=flat&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Pydantic_v2-e92063?style=flat&logo=pydantic&logoColor=white" alt="Pydantic v2">
  <img src="https://img.shields.io/badge/NumPy-013243?style=flat&logo=numpy&logoColor=white" alt="NumPy">
  <img src="https://img.shields.io/badge/Pillow-3776ab?style=flat&logoColor=white" alt="Pillow">
</p>

<p>
  <img src="https://img.shields.io/badge/ONNX_Runtime-005ced?style=flat&logo=onnx&logoColor=white" alt="ONNX Runtime">
  <img src="https://img.shields.io/badge/CLIP_ViT--B%2F32-8e75b2?style=flat&logoColor=white" alt="CLIP ViT-B/32">
  <img src="https://img.shields.io/badge/ExifTool-555555?style=flat&logoColor=white" alt="ExifTool">
  <img src="https://img.shields.io/badge/ffmpeg-007808?style=flat&logo=ffmpeg&logoColor=white" alt="ffmpeg">
</p>

<p>
  <img src="https://img.shields.io/badge/HTML-e34f26?style=flat&logo=html5&logoColor=white" alt="HTML">
  <img src="https://img.shields.io/badge/CSS-1572b6?style=flat&logoColor=white" alt="CSS">
  <img src="https://img.shields.io/badge/JavaScript_(no_build_step)-f7df1e?style=flat&logo=javascript&logoColor=black" alt="JavaScript, no build step">
  <img src="https://img.shields.io/badge/pytest-0a9edc?style=flat&logo=pytest&logoColor=white" alt="pytest">
</p>

</div>

---

## The problem

You come home from an event with 200 photos from five phones. Half arrived through WhatsApp, which strips their real dates, so the gallery shows the cake before the guests arrived.

**Dayroll fixes that.** It groups the photos, lets you decide when each group happened, and writes clean, correctly dated copies into one tidy folder.

<div align="center">
<img src="docs/images/problem-to-solution.svg" alt="Unsorted photos are split into groups, then written back in order" width="900">
</div>

```text
BEFORE                                  AFTER  ("outing mokkys - Dayroll")
IMG-20261214-WA0529.jpg   (no date)     20261214_100000_outing_001.jpg   10:00 +08:00
IMG-20261214-WA0112.jpg   (no date)     20261214_100912_outing_002.jpg   10:09 +08:00
IMG_4471.jpeg             (wrong day)   20261214_101830_outing_003.jpg   10:18 +08:00
...                                     manifest.csv   (what became what)
```

## What it does

| | |
|---|---|
| **Event Sorter** | Reads each file's date from its metadata and file name, and marks the dates it isn't sure about. It groups the photos by what's in them (food, group shots, selfies, cafes), by how similar they look, or by date. You give each group a date, start and end time, drag the cards into order, and move photos between groups. It then writes dated, renamed copies into **one flat folder** with a `manifest.csv`. |
| **Safe by order** | Originals are never edited. Only after every copy is verified do the originals move into `originals-replaced/` inside the event folder, so you can undo it by moving them back. Dates are written with a `+08:00` offset (video dates are stored in UTC). |
| **Offline AI** | Sorting by content uses a small CLIP model (about 156 MB) that you download once, after seeing its size. Every file is checked against a hash. After that it runs on your own machine. Without it, date sorting still works. |
| **Phone access** | Switch on **Allow my phone** on the laptop, open the link on your phone over the same Wi-Fi, and enter a 6-digit code. Edits sync between laptop and phone in about 3 seconds. Five wrong codes lock pairing for 30 seconds. It is off at every start. |
| **PhotoSweep** | Swipe photos into **keep**, **delete** or **maybe**. **Dedupe Mode** finds copies across folders. Photos only move into `keep/`, `delete/` or `maybe/`. Nothing is ever deleted: you empty the folders yourself. |
| **Housekeeping** | Resume any event from "Pick up where you left off". Remove an old event with the ✕ on its card. That only removes Dayroll's record of it, never your photos. |

## Architecture

```mermaid
flowchart LR
    subgraph browser["Browser · plain HTML / CSS / JS"]
        ui["Home, Event Sorter board,<br/>PhotoSweep swipe screen"]
    end

    subgraph app["Dayroll · FastAPI on 127.0.0.1"]
        server["server.py<br/>routes, safety checks"]
        sorter["scanner · dates · grouping<br/>stamper · timeline · events"]
        ai["clip.py<br/>CLIP via ONNX Runtime"]
        sweep["sweep.py<br/>swipe + Dedupe"]
        phone["phone.py<br/>pairing code, Wi-Fi access"]
    end

    tools["ExifTool · ffmpeg"]
    files[("Plain files<br/>output folder, manifest.csv,<br/>one JSON session per event")]
    model[["AI model<br/>downloaded once"]]
    phoneui["Your phone<br/>same Wi-Fi, paired"]

    ui <-- "JSON" --> server
    server --> sorter & sweep & phone
    sorter --> ai
    sorter --> tools
    sorter & sweep --> files
    ai -. loads .-> model
    phoneui <-- "code-paired" --> phone
```

No database, no build step, and no cloud. Your state is real files. Details: [`docs/event-sorter/v2-02-technical-document.md`](docs/event-sorter/v2-02-technical-document.md).

## Private by design

| | |
|---|---|
| 🏠 **Local only** | The app listens on `127.0.0.1`. The one exception is the phone switch, which you turn on yourself. |
| 🚫 **No cloud, no uploads, no analytics** | No accounts, no face recognition, no cloud AI. The only network use is the one-time model download you approve. |
| 🛡️ **Originals are safe** | Output is always copies. `exiftool -overwrite_original` only ever touches files inside an output folder. |
| 📁 **Your data stays yours** | Events, sessions and the model live in `%LOCALAPPDATA%\Dayroll`, outside the project. |

## Honest limits

- **Guessed times.** Photos with no real date (for example WhatsApp images) can't be placed by the app. It spreads them evenly across the time slot you set. In a real 60-photo test, 58 had no camera date, so those times are chosen by you, not recovered.
- **AI looks, it doesn't understand.** Grouping judges how photos look. Flat drawings and screenshots can end up lumped together, and group names can carry numbers like "Food & drinks 2".
- **Wi-Fi access is plain HTTP.** It is only reachable on your private network by a phone that entered the code, but it isn't encrypted. Use it on a network you trust.
- **PhotoSweep sessions don't sync** between devices. Event Sorter ones do.
- **Tested on Windows.** `start.command` is included for macOS but has not been tried. The real-photo test used 60 JPEGs.

## Quick start

> **First time on a computer**
> 1. Install Python 3.12, [uv](https://docs.astral.sh/uv/), [exiftool](https://exiftool.org) and (optional, for video thumbnails) ffmpeg.
> 2. `git clone https://github.com/farahjayy/Dayroll.git`
> 3. Open the `app` folder and double-click **`setup.bat`** once (needs internet).
>
> **Every time after that**
> Double-click **`start.bat`** (Windows) or `start.command` (macOS). Your browser opens Dayroll. Keep the terminal window open while you use it, and close it to stop.

From a terminal: `cd app`, then `.venv\Scripts\python.exe run.py` (Windows) or `.venv/bin/python run.py` (macOS). Flags: `--port`, `--no-browser`.

A new computer starts clean: events, sessions and the AI model are not part of the repo.

<details>
<summary>Using Claude Code? Paste this instead</summary>

> Clone https://github.com/farahjayy/Dayroll.git, set up the app in `app/` (`uv venv --python 3.12 .venv`, then install `requirements.txt`) and start it.

</details>

## Tests

| What | Command |
|---|---|
| Everything | `cd app`, then `.venv\Scripts\python.exe -m pytest` |
| With coverage (about 90%) | `.venv\Scripts\python.exe -m pytest --cov=eventsorter` |

124 tests. Three of them only run once the AI model is installed.

## Repository layout

```text
app/
├── run.py  start.bat  setup.bat    launch and one-time setup
├── eventsorter/                    scanner, dates, grouping, AI (CLIP), stamper, phone access
├── static/                         plain HTML / CSS / JS, no build step
└── tests/
docs/
├── event-sorter/                   concept, technical doc, decisions, how-to, UI spec
├── photosweep/                     concept, technical doc, decisions, how-to
└── screenshots/
```

## Documentation

| Doc | What's in it |
|---|---|
| [`docs/event-sorter/v2-01-concept-document.md`](docs/event-sorter/v2-01-concept-document.md) | What Event Sorter is for and how it should feel |
| [`docs/event-sorter/v2-02-technical-document.md`](docs/event-sorter/v2-02-technical-document.md) | How it works: scanning, grouping, stamping, phone access, sync |
| [`docs/event-sorter/v2-03-decisions-log.md`](docs/event-sorter/v2-03-decisions-log.md) | The firm decisions, and why |
| [`docs/event-sorter/v2-04-how-to-use-guide.md`](docs/event-sorter/v2-04-how-to-use-guide.md) | Step by step use |
| [`docs/event-sorter/v2-05-ui-design-spec.md`](docs/event-sorter/v2-05-ui-design-spec.md) | The look and feel |
| [`docs/photosweep/`](docs/photosweep/) | The same four documents for PhotoSweep |
| [`CLAUDE.md`](CLAUDE.md) | The project's rules for Claude Code |

*Dayroll was formerly called PhotoSweep. Built by [farahjayy](https://github.com/farahjayy).*
