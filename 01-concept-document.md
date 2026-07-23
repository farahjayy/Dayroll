# Concept Document — Photo Sweep App

**Working title:** PhotoSweep (placeholder — change later)

## Problem

Photos are scattered across phone gallery, SSD, and Google Photos. Manually reviewing and deleting is slow and tedious.

## Solution

A local, swipe-based photo triage tool. Consolidate all photos into one local folder, then rapidly sort each one into Keep / Delete / Maybe using swipe gestures or arrow keys.

## Core Workflow

1. Download/copy photos from phone, SSD, Google Photos into one local folder
2. Open the app in the browser, point it at that folder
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

- No AI duplicate detection
- No auto-upload/sync
- No mobile app version
- No cloud storage integration (Google Photos export is manual, done by the user beforehand)
- No in-app HEIC conversion (handled separately — see Decisions Log)

## Key Design Principle

Every swipe is an instant, permanent file-system action — not a staged change waiting for a final "Save." This avoids any risk of losing progress if the app closes, crashes, or the laptop shuts down mid-session.
