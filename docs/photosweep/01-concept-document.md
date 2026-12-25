# Concept Document — PhotoSweep

**Name:** PhotoSweep, one of the two tools inside **Dayroll** (the other is the Event Sorter). It opens from the Dayroll home screen.

> **Now part of the Dayroll app.** PhotoSweep started as a single HTML file. It has been rebuilt inside the Dayroll app (`app/`) with the same Keep / Delete / Maybe swiping and Dedupe Mode. The workflow and safety rules below are unchanged. What changed in the rebuild is in `02-technical-document.md` ("Inside Dayroll") and `03-decisions-log.md`.

## Problem

Photos are scattered across phone gallery, SSD, and Google Photos. Manually reviewing and deleting is slow and tedious.

## Solution

A local, swipe-based photo triage tool. Consolidate all photos into one local folder, then rapidly sort each one into Keep / Delete / Maybe using swipe gestures or arrow keys.

## Core Workflow

1. Download/copy photos from phone, SSD, Google Photos into one local folder
2. Open Dayroll, choose **PhotoSweep**, point it at that folder
3. App shows one photo at a time
4. User decides:
   - Swipe right → Keep
   - Swipe left → Delete
   - Swipe up/down → Maybe (decide later)
5. App physically moves the file into a matching subfolder — nothing is deleted immediately
6. Counter shows progress (e.g. "142 of 380 left")
7. When done, user manually reviews the `delete/` folder and permanently removes those files whenever ready

## Folders Created Automatically

- `keep/`
- `delete/`
- `maybe/`

## Features

- Swipe (mouse drag / trackpad) or arrow keys — whichever is easier
- Progress counter
- Undo last action via on-screen button **and Ctrl+Z**
- Skip / go back to previous photo
- Batch pacing: default batch size of 200 photos per session, with a prompt to load the next batch — adjustable, not a hard technical limit
- No auto-delete — `delete/` folder is staging only; user empties it manually later
- Works fully offline, no accounts, no cloud dependency

## Explicitly NOT Included (unless requested later)

- No auto-upload/sync
- No mobile app version
- No cloud storage integration (Google Photos export is manual, done by the user beforehand)
- No converting of HEIC originals (the Dayroll rebuild can now *show* HEIC photos, but never converts the files; see Decisions Log)

## Key Design Principle

Every swipe is an instant, permanent file-system action — not a staged change waiting for a final "Save." This avoids any risk of losing progress if the app closes, crashes, or the laptop shuts down mid-session.

## Dedupe Mode

### Problem

Photos exported from multiple Google Photos accounts (never organized before upload) end up combined into one working set with real duplicates and near-duplicates scattered across them — different filenames, different compression, mismatched or unreliable dates/metadata. Manually spotting these is tedious and error-prone.

### Solution

A second mode, selectable from a tab next to Sort Mode ("Swipe sort" / "Dedupe"). The user adds one or more folders (e.g. one per Google account export); the app scans all of them as a single combined working set, groups likely-duplicate photos by confidence tier, suggests which copy to keep in each group, and — on confirmation — moves the rest to a `delete/` staging folder. Nothing is ever auto-permanently-deleted, matching Sort Mode's safety model.

### Core Workflow

1. Switch to Dedupe Mode
2. Click "Add Folder" once per source folder (repeatable — no limit)
3. Click "Start Scan" — the app indexes, hashes, and compares every photo across all selected folders, showing progress as it goes
4. Review the resulting duplicate groups. Each photo in a group is labeled by confidence:
   - **Exact** — byte-identical file
   - **High confidence** — visually near-identical (same photo, different resolution/compression)
   - **Possible match — please confirm** — may be a cropped/screenshot version of another photo in the group (e.g. status bar/home bar trimmed); expected to occasionally miss real duplicates or flag non-duplicates
5. The app pre-selects a suggested "keep" per group (based on pixel dimensions, not file size) — click any other photo in the group to override
6. Click "Confirm" on a group to move every other copy in that group into a `delete/` folder — created inside whichever original source folder that copy came from
7. Repeat for remaining groups; the app never shows which source folder/account any given photo came from

### Explicitly NOT Included in Dedupe Mode

- No organizing into event folders (manual, outside this app, after sorting/deduping)
- No tracking or display of which source folder/account a photo came from
- No auto-permanent-delete — `delete/` is staging only, same as Sort Mode
- No caching/persistence of scan results between sessions — every scan recomputes from scratch when the app is reopened (an accepted trade-off, not a bug)
