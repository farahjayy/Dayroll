# Decisions Log — Photo Sweep App

A running record of key choices made during planning, and why — useful for future reference if revisiting or modifying the app.

- **No mobile app.** iOS/Android photo library access is too restrictive/complex for this use case (especially iOS's locked-down Photos framework). A local desktop app achieves the same goal far more simply.

- **Single HTML file, no server, no install.** Keeps the tool permanent and portable. Nothing to host, nothing to break from updates, no dependency on any service staying online.

- **Chrome/Edge only.** Required because only these browsers currently support the File System Access API needed to read/write real local folders directly.

- **Instant move per swipe, not a batch "Save."** Each swipe is a complete, permanent file-system action the moment it happens. This avoids any in-memory session that could be lost to a crash, closed tab, or dead battery.

- **No auto-delete.** The `delete/` folder is a staging area only. Permanently removing those files is a manual, deliberate step done by the user afterward — never automatic.

- **Batch size (default 200 photos).** Chosen for pacing/psychological reasons, not a technical limit — the app can handle thousands of queued photos. Adjustable if more or fewer per session is preferred.

- **HEIC conversion handled separately, outside the app.** Keeps the tool lightweight and dependency-free. iPhone-format photos should be converted to JPG beforehand via a separate one-time script or tool.

- **No database, no localStorage, no cloud sync.** This directly addresses a past problem where a previous app's data reset after being opened on a different device. Here, everything lives as real files on the real SSD — there is no separate data layer that can desync, expire, or corrupt.

- **Ctrl+Z as undo shortcut**, in addition to an on-screen undo button, for fast correction of accidental swipes.

## Dedupe Mode Decisions

- **Per-source `delete/` folders, not one consolidated staging folder.** When a duplicate loses, it moves into a `delete/` subfolder inside whichever originally-selected folder it came from — the same convention Sort Mode already uses. Chosen over asking the user to pick one shared destination folder up front, since it needs no extra folder-picker step or extra permissions, and keeps every folder's own `delete/` self-contained.

- **Crop/screenshot check always runs automatically, as part of one combined scan** — not a separate opt-in pass. Simpler UX, matches the "scan recomputes every time" model used for the other two layers. To keep this affordable, the check is gated to a narrow set of geometrically-plausible candidate pairs before any pixel comparison runs (see Technical Document for the exact gating rules).

- **HEIC/RAW/TIFF/PSD (and other canvas-undecodable formats) participate in exact-match only.** They're still scanned and can be caught as byte-identical duplicates, but they're excluded from the perceptual and crop/screenshot layers since the browser can't decode them to pixels. This was flagged upfront since it's the layer most likely to matter for a multi-account Google Photos export that includes iPhone photos.

- **No per-group undo in Dedupe Mode.** Sort Mode's Ctrl+Z applies only to Sort Mode's own action stack. A confirmed Dedupe group move can still be reversed manually via Finder/Explorer (files only move to `delete/`, never permanently deleted), consistent with the staging-only safety model — but there's no in-app one-click undo for it yet. Flagged as worth reconsidering if it turns out to matter in practice.

- **Perceptual match uses difference-hash (dHash) only, not average-hash.** The spec allowed either; dHash was chosen for being somewhat more robust to lighting/exposure differences between re-compressed copies of the same photo. Threshold is 10 differing bits out of 64 — an unspecified constant, chosen conservatively to favor missing a few duplicates over flagging unrelated photos as duplicates.

- **Crop/screenshot detection is scoped narrowly to near-full-frame trims** (e.g. status bar/home bar removed from a screenshot), not generic arbitrary-scale/arbitrary-position cropping. This was the scenario described in the original spec and keeps the check computationally tractable at O(candidate pairs) instead of O(n²) full sliding-window search across every image at every scale. A pair only gets checked if the smaller image's dimensions fit inside the larger's, their aspect ratios are within 15%, and the smaller retains at least 50% of the larger's area — all unspecified constants chosen to bound cost while matching the described use case.

- **Folder indexing is flat (direct children only), matching Sort Mode's convention.** This has the side effect of automatically skipping any `keep/`, `delete/`, or `maybe/` subfolder left behind by a previous Sort Mode or Dedupe Mode session on that same folder, with no special-case code needed — `entries()` only yields files at that level, not subdirectories.
