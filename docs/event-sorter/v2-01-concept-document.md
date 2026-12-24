# Concept Document v2 — Dayroll Event Sorter

**Name:** **Dayroll** (formerly PhotoSweep): the camera roll of one day, put back in order.

**Status:** v2 scale-up of the project formerly called PhotoSweep. The original swipe tool (Keep / Delete / Maybe) is unchanged and lives on as "Swipe Sweep". This document describes the new mode, **Event Sorter**.

## Problem

Photos from one short event (a day hangout, a weekend getaway) come from many places: the user's phone, a camera, an iPad, and — most of the mess — photos friends send through WhatsApp.

WhatsApp strips the original capture date and time when photos are received as media (not as a file/document). The gallery then shows the time the photo was downloaded, not the time it was taken. Result: one event is scattered across the gallery, mixed with other days, and in the wrong order.

## Solution

A local tool that takes the batch of photos from one event and puts them back in the right order:

1. User gives the tool a folder with all photos and videos of one event.
2. AI groups similar photos (food, selfies, cafe, scenery, group photos, duplicates…).
3. User reviews the groups, moves photos between groups, and reorders groups and photos.
4. User gives the event date (or dates) and the approximate start and end time.
5. The tool rewrites the date and time of every file so they follow the user's order, and saves the result as **one flat folder**.

## The End Result (Important)

**One folder. No sub-folders. All photos sorted in the order the user chose.**

Groups exist only as a working aid during review. They are never created as folders in the output. In any gallery or file explorer, sorting by date taken, date modified, or file name must all show the same correct order.

## Core Workflow

1. User copies the event's photos to the laptop (from phone via USB, WhatsApp media folder, camera, iPad export).
2. Open Event Sorter, pick the folder, enter event name, date(s), start/end time. Timezone defaults to Asia/Kuala_Lumpur (+08:00).
3. Scan: tool reads existing metadata, makes thumbnails, runs AI grouping, flags duplicates.
4. Review board: drag photos between groups, reorder groups, reorder photos inside a group, mark photos to leave out, check the live "final order" ribbon.
5. Preview: see first/last timestamps, new file names, warnings.
6. Stamp: tool writes copies into a new output folder with corrected dates, times, timezone and sortable file names.
7. User copies the output folder back to the phone/gallery and removes the old copies.

## Features

**Must have**
- Scan a folder of photos (JPG, PNG, WebP, HEIC) and videos (MP4, MOV)
- Read whatever date information exists (EXIF, WhatsApp-style file names, file date) and remember how trustworthy each one is
- Local AI grouping by content, plus duplicate / near-duplicate detection
- Review board with drag and drop, rename group, merge / split group, leave-out marking, undo/redo
- Events that span more than one day (weekend getaway): each day has its own date and start/end time
- Timestamps spread evenly across the day's time window in the user's final order, at least 1 second apart
- Timezone written correctly (default +08:00)
- Output is a copy in one flat folder; originals are never modified
- Sortable file names, e.g. `20261213_143000_cafe-hangout_007.jpg`
- A `manifest.csv` in the output folder (original name → new name → new time)
- Cute, friendly interface (see `v2-05-ui-design-spec.md`)

**Nice to have later**
- Per-group time blocks (e.g. cafe 2:00–3:30 pm, mall 4:00–6:00 pm)
- One home screen that also launches Swipe Sweep inside the same app
- Saving group-label presets the user prefers

## Explicitly NOT Included

- No cloud, no accounts, no uploading photos anywhere. Everything runs on the laptop.
- No face recognition or naming people.
- No mobile app. (Phone ↔ laptop transfer is manual.)
- No editing of originals in place, and no deleting of any file.
- No editing of an iPhone/iPad Photos library in place (user exports originals first).
- No photo editing (crop, filters, etc.).

## Key Design Principles

- **Originals are sacred.** Output is always written as new copies. Original files are verified unchanged at the end.
- **The user has the final say.** AI only suggests groups; the user decides order.
- **Real files are the state.** No database. Output folder and manifest are real files; the review session is autosaved to one plain JSON file so a crash loses nothing.
- **Local only.** The only network use allowed is the one-time download of the AI model, which the user approves first.

## Success Criteria

On a real test event of about 100 mixed photos:
- Output folder sorted by name, by date taken and by date modified gives the same order.
- The phone gallery and Google Photos show the right date and the order the user chose, with no hour shift.
- The original files are byte-for-byte unchanged.
- The user can go from "pick folder" to "output ready" in under 15 minutes of their own time.
