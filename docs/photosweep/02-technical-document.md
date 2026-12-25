# Technical Document — PhotoSweep

## Inside Dayroll (current build)

PhotoSweep now runs inside the Dayroll app, next to the Event Sorter. The single HTML file (`photosweep.html`) has been retired; it stays in git history. The behaviour and the safety model are the same as the original, described further down. Only the plumbing changed:

| | Original single file | Inside Dayroll |
|---|---|---|
| Where it runs | `photosweep.html` opened in Chrome/Edge | Dayroll's local Python server (`127.0.0.1` only) and its browser page, `#/sweep` |
| Folder access | File System Access API, re-allowed each session | Native folder picker or a pasted path; Python moves the files |
| Code | One HTML file | `app/eventsorter/sweep.py` (logic), `/api/sweep/*` and `/api/dedupe/*` in `server.py`, `app/static/js/sweep.js` (screen) |
| Browsers | Chrome/Edge only | Any modern browser |
| HEIC | Not shown; convert first | Shown (converted to JPEG on the fly for display only; the file itself is never converted) and included in every Dedupe layer |
| Exact-match hash | SHA-256 | SHA-1 (same as the Event Sorter; only used to spot identical bytes) |
| Videos in Sort Mode | Images only | Videos are included and can be played on the card. Dedupe stays photos only. |
| State | In memory per browser tab | In memory per app run. No database, no files of its own. The `keep/`, `delete/`, `maybe/` folders are still the real result. |

Unchanged: arrow keys and swipe (120 px drag) for Keep / Delete / Maybe, Ctrl+Z and an Undo button, Back and Skip, the batch prompt every 200 photos, `delete/` as staging only, flat folder indexing (so earlier `keep/`, `delete/`, `maybe/` sub-folders are skipped), Dedupe tiers (Exact / High confidence / Possible match), dHash threshold 10 bits, crop-check gating (aspect within 15 %, at least 50 % of the area), keeper = most pixels, and per-source `delete/` folders. A name clash inside a target folder gets " (2)" added; nothing is overwritten.

## Original single-file version (history)

The sections below describe the original `photosweep.html` and are kept for reference.

## Platform

Single self-contained `.html` file. Opened directly in Chrome or Edge (double-click, no server, no install).

## Why This Approach

- The browser's **File System Access API** (Chrome/Edge only — not Firefox/Safari) lets a webpage request permission to read/write a real local folder
- No backend, no npm, no build step — just one file
- Runs 100% client-side; photos never leave the machine, no network calls required for core sorting functionality

## Core Tech

- HTML + vanilla JavaScript (no framework needed for this scope)
- `window.showDirectoryPicker()` → user grants access to one folder per session
- Reads image files from that folder into an in-memory list (metadata/references only, not all image data at once)
- On swipe/keypress: uses the File System Access API to write the file into the target subfolder (`keep/`, `delete/`, or `maybe/`) and remove it from the original location — i.e., a real move operation

## Interaction Handling

- Touch/mouse drag events for swipe gesture with visual card-drag feedback
- Keyboard fallback:
  - `←` = Delete
  - `→` = Keep
  - `↑` / `↓` = Maybe
  - `Ctrl+Z` = Undo (also available as an on-screen button)
- Undo = maintains a small in-memory history stack of recent moves so they can be reversed

## Batching

- Default batch size: 200 photos per session
- After a batch completes, app prompts "Load next 200?"
- Not a performance limit — a pacing choice. The app can technically handle thousands of queued photos since only the current (and possibly next) image is loaded into memory at a time
- Batch size should be a simple configurable constant in the code

## State Per Session

- Folder handle (kept in memory only for that browser session — must be reselected on a fresh launch; browser does not persist this silently, for security reasons)
- List of remaining files, current index
- Undo history stack

## Persistence Model (Important)

- **No database. No localStorage. No IndexedDB used as a data store. No cloud sync.**
- All "state" that matters is the real file system — actual files sitting in real folders (`keep/`, `delete/`, `maybe/`) on the user's SSD
- This means there is nothing to reset, corrupt, or lose sync with across devices or browser sessions. Moving a file is the save.

## Reauthorization Behavior

- Reauthorization is only needed on a fresh browser session (e.g., browser fully closed and reopened, or computer restarted)
- Chrome can often remember the folder handle and just needs a quick "Allow access again?" confirmation — not a full re-navigation of the file system
- Opening the file on a different device will not see the same folder, since it's tied to that machine's local disk — this is expected, not a bug

## HEIC (iPhone Photo Format) Handling

- **Decision: not handled inside this app.** See Decisions Log for rationale
- HEIC photos should be converted to JPG/PNG *before* being sorted with this tool, via a separate one-time script or tool
- This keeps the swipe app lightweight, fast, and dependency-free

## Limitations to Know Upfront

- Chrome/Edge only (Safari and Firefox do not reliably support the File System Access API)
- Folder access must be reauthorized each fresh browser session (browser security requirement, cannot be bypassed)
- Very large flat folders (thousands of files) may take a brief moment to index initially — sorting itself remains one-photo-at-a-time and stays fast regardless of total count
- HEIC files will not preview correctly unless pre-converted

## Explicitly Not Needed

- No database
- No server
- No build tools or package installation — a single HTML file is the entire deliverable

## Dedupe Mode

A second top-level mode in the same `photosweep.html` file, toggled via a header switcher. Switching modes doesn't touch Sort Mode's state (`rootHandle`, `queue`, `undoStack`, etc.) — the two modes run side by side in the same script, sharing only generic helpers (`getExt`, `moveFile`, `uniqueNameFor`, `showToast`, the extension sets).

### Multi-folder input

`window.showDirectoryPicker()` only returns one folder per call — there's no native multi-folder picker — so "Add Folder" is clickable repeatedly. Each added folder is tracked as `{ dirHandle, name, deleteHandle }` in a `dedupeFolders` array; `FileSystemHandle.isSameEntry()` prevents adding the same folder twice. Each folder is indexed non-recursively (direct children only, same convention as Sort Mode) — this also means any `keep/`, `delete/`, or `maybe/` subfolder from a prior Sort Mode or Dedupe Mode session on that folder is automatically skipped, since `entries()` only yields files, not the directories themselves.

### Detection pipeline (three layers, run automatically as one combined scan)

Every scan recomputes from scratch — no hashes are cached or persisted between sessions, consistent with the no-database/no-localStorage rule. The whole pipeline is chunked with periodic `await` yields (`setTimeout(0)`) so the UI stays responsive, and a progress bar/label tracks each phase.

1. **Indexing** — direct children of each selected folder, filtered to known image extensions (same `SUPPORTED_EXT`/`UNSUPPORTED_IMAGE_EXT` lists as Sort Mode).
2. **Exact match** — SHA-256 of full file bytes (`crypto.subtle.digest`), applied to every file regardless of format (including HEIC/RAW/etc., since this layer only needs raw bytes). Identical hash → identical file, grouped via a hash-bucket map.
3. **Visual/perceptual match** — canvas-decodable formats only (`createImageBitmap`, so HEIC/RAW/TIFF/PSD are excluded from this layer and the next — they only participate in exact-match). Each image is downscaled to a small grayscale grid; a 64-bit difference-hash (dHash) is derived from that grid. Two images are a "High confidence" match if their dHash Hamming distance is ≤ 10 bits (out of 64) — a constant (`DHASH_THRESHOLD`), not specified by the original brief, chosen conservatively to favor fewer false positives.
4. **Possible crop/screenshot match** — scoped specifically to near-full-frame trims (e.g. a phone status bar/home bar removed), not arbitrary-scale cropping. A pair is only tested if: the smaller image's pixel dimensions fit within the larger's, their aspect ratios are within 15% of each other, the smaller retains at least 50% of the larger's area, and they aren't already linked by a stronger match. Both images' grayscale grids (already computed for the dHash step, long side = 40px) are rescaled to a common width, then the smaller is slid over the larger (small vertical range, ±8% horizontal range) to find the best-aligning offset by mean-absolute-difference. A pair below the difference threshold is labeled "Possible match — please confirm." This is a narrower, cheaper check than generic containment search at arbitrary scale/rotation, and is expected to occasionally miss real duplicates or flag non-duplicates, per spec.

### Grouping

All three layers feed a single union-find (disjoint-set) structure — a group is a connected component of size ≥ 2. Each item is labeled with the *strongest* tier of any edge it has within its group (Exact > High confidence > Possible match), so a group can legitimately mix tiers (e.g. two items exact-matching each other, a third only possibly-matching one of them via the crop layer).

### Best-copy suggestion

Within a group, the suggested "keep" is the item with the largest `width × height` among items with known dimensions (never file byte size, since a cropped screenshot saved as PNG can be larger than the true original despite being the worse copy). If no item in a group has known dimensions (e.g. a group formed entirely from exact-matched HEIC/RAW files), the suggestion falls back to the first-indexed item — reasonable since those files are already byte-identical, so which one is "kept" is arbitrary. The user can click any other item in the group to override the suggestion before confirming.

### Confirming a group

Per-source `delete/`, not a single consolidated folder: when a group is confirmed, every non-kept item moves into a `delete/` subfolder created (on demand) inside *its own original source folder* — reusing the same `moveFile()` helper Sort Mode uses. This avoids requiring an extra "pick a staging folder" step and needs no permissions beyond the folders the user already selected. There is no per-group undo in Dedupe Mode (unlike Sort Mode's Ctrl+Z) — a confirmed move can still be reversed manually via Finder/Explorer before the user empties `delete/`, consistent with the staging-only safety model.

### Performance notes

- No hash caching between sessions — every scan recomputes from scratch (accepted trade-off, not a bug).
- The exact-match and perceptual-match layers are effectively O(n) and O(n²) respectively, but the O(n²) pairwise Hamming-distance comparisons are cheap bitwise operations; the expensive part is the one-time O(n) canvas decode.
- The crop/screenshot layer would be the most expensive if run on every pair, so it's gated to a small set of geometrically-plausible candidates before doing any pixel comparison.
- No hard cap is enforced on photo count — for very large combined sets (tens of thousands of photos), the O(n²) comparison passes will take proportionally longer, but the UI stays responsive throughout since everything is chunked.
