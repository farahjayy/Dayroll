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
