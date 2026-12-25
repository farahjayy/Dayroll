# How-to-Use Guide — PhotoSweep

## Opening PhotoSweep

1. Start Dayroll: double-click `start.bat` (Windows) or `start.command` (macOS) in the `app` folder. The browser opens by itself. Keep the black terminal window open while you use it.
2. On the Dayroll home screen, choose **PhotoSweep**.

## Each Session

1. Click **Choose folder…** (or paste a folder path and click **Use**)
2. Choose the folder containing the photos to sort (from phone/SSD/Google Photos)
3. PhotoSweep shows photo #1 and how many are left

## Sorting Photos

| Action | Result |
|---|---|
| Swipe right / → arrow | Keep |
| Swipe left / ← arrow | Delete |
| Swipe up or down / ↑↓ arrow | Maybe (decide later) |
| Ctrl+Z / Undo button | Reverses the last swipe |
| Back / Skip buttons | Go to the previous / next photo without sorting |

Videos show up too and can be played on the card before you decide.

Each swipe moves the file immediately. It is not "saved" later — it's already done the moment you swipe.

## When a Batch Finishes

- The app asks "Load next 200?" — click yes to continue, or close the app and return anytime
- Progress is never lost, since files are already sorted into folders as you go

## After Sorting Is Done

- Open the `delete/` folder manually (in Finder/Explorer)
- Review it once as a safety check, if desired
- Permanently delete those files yourself — the app never auto-deletes anything
- The `maybe/` folder is for revisiting later — reopen the app pointed at just that folder to re-sort it whenever ready

## Troubleshooting

- **Nothing showing?** Make sure the folder has image files directly inside it, not buried in nested subfolders
- **HEIC (iPhone) photos** preview normally. Your files are never converted.

## Dedupe Mode

Use this when you've combined exports from multiple Google Photos accounts (or any other source) and want to find duplicate or near-duplicate photos before sorting.

### Scanning

1. Click the **Dedupe** tab
2. Click **Add folder…** (or paste a path and click **Use**) once per folder you want included — repeat for as many folders as you like (e.g. one per Google account export). They're combined into one working set; the app never shows or tracks which folder a photo came from
3. Click **Start Scan** — a progress bar shows what phase it's on (exact match → visual match → possible crops → building groups). Large combined sets can take a while; the app stays responsive while it works
4. The scan is not saved anywhere — reopening the app or starting a new scan recomputes everything from scratch

### Reviewing groups

Each group of likely duplicates shows every copy found, labeled by confidence:

| Label | Meaning |
|---|---|
| **Exact** | Byte-for-byte identical file, even if renamed |
| **High confidence** | Visually the same photo at a different resolution/compression |
| **Possible match — please confirm** | May be a cropped/screenshot version (e.g. status bar trimmed) — double-check before confirming, since this layer can miss real duplicates or flag unrelated photos |

One copy per group is pre-highlighted as the suggested keep, chosen by pixel dimensions (not file size) — a bloated-but-worse screenshot won't get suggested over a smaller true original. Click any other photo in the group to change which one is kept.

### Confirming

Click **Keep the selected one, move the others to delete/** on a group to move every other copy in that group into a `delete/` folder — created inside whichever original folder that copy came from. The kept copy is left untouched in place. As with Sort Mode, nothing is permanently deleted; review each source folder's `delete/` subfolder yourself whenever you're ready.

### Notes

- HEIC photos get every check. Formats Dayroll can't decode (RAW, PSD and similar) are only checked for exact-byte duplicates
- There's no dedicated undo button for Dedupe Mode confirmations — if you confirm a group by mistake, move the file back out of `delete/` manually before you empty it
