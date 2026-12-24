# How-to-Use Guide v2 — Dayroll Event Sorter

(Swipe Sweep's guide is `04-how-to-use-guide.md` and is unchanged.)

## Before You Start: Get the Photos onto the Laptop

Put **all photos and videos of one event** into one folder on the laptop. Keep a separate folder per event.

- **From the phone:** connect by USB and copy. WhatsApp received photos are usually in `Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Images` (and `Sent` inside it). Videos are in `WhatsApp Video`. Your own camera photos are in `DCIM/Camera`.
- **From the camera:** copy from the SD card.
- **From the iPad:** export or AirDrop **originals** to the laptop (a Photos library can't be edited in place).
- Do not rename or edit the originals. Event Sorter never changes them anyway.

## Starting the App

1. Double-click `start.bat` (Windows) or `start.command` (macOS) in the `app` folder, or run `python run.py`.
2. The browser opens at the local address. Keep the black terminal window open while you use it.

## Step by Step

1. **Home:** choose **Event Sorter**.
2. **New event:** pick the photo folder, give the event a name (e.g. "Cafe hangout"), set the date and the approximate start and end time. For a weekend getaway add a day for each date. Timezone is already Malaysia time (+08:00).
3. **Scan:** watch the photos swirl while the app reads dates, makes thumbnails and groups similar photos. Duplicates are flagged.
4. **Review board:**
   - Drag photos between groups, rename groups, merge or split them.
   - Drag group cards to change the order of groups; drag photos inside a group to change their order.
   - Mark photos you don't want as **Leave out** (they just won't be copied).
   - Watch the **Final order** ribbon at the bottom: it's exactly the order that will be written. Times shown there are the new times.
   - `Ctrl+Z` / `Ctrl+Shift+Z` for undo / redo. Progress autosaves.
5. **Preview:** check the first and last time, the new file names and any warnings, then press **Stamp**.
6. **Done:** the app shows the output folder. It contains only the sorted photos and `manifest.csv`. Press **Open folder**.

## After: Putting Photos Back on the Phone

1. Copy the output folder to the phone (for example into `DCIM`).
2. **Delete the old copies** of those photos from the phone, otherwise every photo appears twice.
3. If the gallery still shows old dates, restart the gallery app or the phone so it rescans.
4. If you use Google Photos: upload the new copies, then delete the old ones.

## Tips

- For future events, ask friends to send photos on WhatsApp as **Document / File** (not as photo). That keeps the real date and time.
- Photos with a weak date source (filename or file time only) are marked in the app. They are the ones most likely to be in the wrong place, so check them first.
- Keep original folders until you've checked the output in your gallery.

## Troubleshooting

- **"exiftool not found":** the app tells you how to install it for your system. Install it, then restart the app.
- **Photos show a wrong hour in the gallery:** check the timezone on the event screen (+08:00 for Malaysia).
- **Video date looks wrong:** report it; video dates are stored in UTC and the app is tested on this, but galleries vary.
- **The scan is slow the first time:** the AI is reading every photo. The next time the same event is opened it's instant.
- **A file is listed as "date stored in file time only":** its format can't hold a proper capture date. The order is still right in most apps.
