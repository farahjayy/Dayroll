# Technical Document — Photo Sweep App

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
