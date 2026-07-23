# Build Prompt for Claude Code — Photo Sweep App

I want you to build a local, single-file web app for sorting through photos quickly — a Tinder-style swipe interface, but for keeping/deleting/deferring photos instead of matching people.

I've attached four planning documents alongside this prompt:
- `01-concept-document.md` — what the app does and why
- `02-technical-document.md` — how it should be built, technical constraints
- `03-decisions-log.md` — key decisions already made and the reasoning behind them
- `04-how-to-use-guide.md` — how I expect to use it day-to-day

**Please read all four before writing any code.** They contain firm decisions, not just suggestions — please follow them rather than defaulting to your own typical patterns (e.g. don't add a database, don't build this as a multi-file project, don't add cloud/auth features).

## What to Build

A single self-contained `.html` file (e.g. `photosweep.html`) that:

1. Lets me select a local folder on my laptop using the File System Access API (`window.showDirectoryPicker()`)
2. Loads image files from that folder in batches (default 200 at a time, configurable)
3. Shows one photo at a time, full-screen-ish, with a card that can be dragged
4. Supports sorting via:
   - Swipe right / → arrow key = **Keep**
   - Swipe left / ← arrow key = **Delete**
   - Swipe up or down / ↑ or ↓ arrow key = **Maybe**
5. On each decision, **immediately** moves the actual file (not a copy) into a corresponding subfolder created inside the selected folder: `keep/`, `delete/`, `maybe/`
6. Shows a running progress counter (e.g. "142 of 380 left in this batch")
7. Supports Undo via **Ctrl+Z** and an on-screen Undo button, reversing the most recent move
8. When a batch finishes, prompts to load the next batch
9. Handles the edge case where a file can't preview (e.g. unsupported format like HEIC) by clearly labeling it (e.g. "Preview unavailable — sort using Keep/Delete/Maybe buttons") rather than crashing or silently skipping it

## Hard Constraints (Please Don't Deviate)

- **No backend, no server, no build step.** One HTML file, works by double-clicking it open in Chrome or Edge.
- **No database, no localStorage, no IndexedDB used as a persistent data store, no cloud sync of any kind.** All state that matters is real files in real folders on disk. This is a firm requirement — see the Decisions Log for why.
- **No auto-permanent-delete.** The `delete/` folder is staging only. The app should never delete a file outright — only move it there for me to review and delete manually later.
- **No HEIC-to-JPG conversion built into the app.** I'll convert HEIC files separately before using this tool. Just handle them gracefully if I forget to convert one (see edge case above).
- Chrome/Edge only is fine — no need to support Firefox/Safari.
- Keep the code as simple and dependency-free as possible. Vanilla JS is preferred over pulling in a framework, given the small scope.

## What I'd Like From You

1. Ask me anything that's genuinely ambiguous after reading the docs — don't guess on things that materially change behavior
2. Build the working `photosweep.html` file
3. Briefly explain, after building, any part where you made a judgment call not explicitly covered in the docs, so I know what to double check
4. Let me know how to actually run it (I'll be opening it directly in Chrome/Edge, no install expected)

Please treat the four attached documents as the source of truth for scope and design decisions — if something in this prompt seems to conflict with them, the documents win.
