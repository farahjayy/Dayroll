# How-to-Use Guide v2 — Dayroll Event Sorter

(PhotoSweep's guide is `docs/photosweep/04-how-to-use-guide.md`.)

## Before You Start: Get the Photos onto the Laptop

Put **all photos and videos of one event** into one folder on the laptop. Keep a separate folder per event.

- **From the phone:** connect by USB and copy. WhatsApp received photos are usually in `Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Images` (and `Sent` inside it). Videos are in `WhatsApp Video`. Your own camera photos are in `DCIM/Camera`.
- **From the camera:** copy from the SD card.
- **From the iPad:** export or AirDrop **originals** to the laptop (a Photos library can't be edited in place).
- Do not rename or edit the originals. Event Sorter never changes them; at the end it only moves them into an `originals-replaced` folder.

## Starting the App

1. Double-click `start.bat` (Windows) or `start.command` (macOS) in the `app` folder. Or open a terminal in `app` and run `.venv\Scripts\python.exe run.py` (Windows) / `.venv/bin/python run.py` (macOS).
2. The browser opens at the local address (`http://127.0.0.1:8765`, or another free port). Keep the black terminal window open while you use it. Close it to stop Dayroll.

## Step by Step

1. **Home:** after the short loading screen, choose **Event Sorter**.
2. **New event:**
   - Pick the photo folder (**Choose folder…**, or paste its path and click **Use**). Dayroll shows how many photos and videos it found and suggests a date.
   - Pick how to sort: **Look-alike moments** (recommended), **What's in them** (needs the AI model, a one-time ≈ 156 MB download you approve first), or **Existing dates**.
   - Give the event a name (e.g. "Cafe hangout") and a rough date, start and end time. Timezone is already Malaysia time (+08:00). Press **Sort my photos**.
3. **Scan:** watch the photos swirl while the app reads dates, makes thumbnails and groups similar photos. Duplicates are flagged.
4. **Review board:**
   - Give each group its **time slot** (date, start, end) on its card. For a weekend trip, just use a different date on Sunday's groups. **Fit times to card order** lines the slots up again in the order of the cards.
   - Drag photos between groups, rename groups, merge or split them.
   - Drag group cards to change the order of groups; drag photos inside a group to change their order.
   - Mark photos you don't want as **Leave out** (they just won't be copied).
   - Watch the **Final order** ribbon at the bottom: it's exactly the order that will be written. Times shown there are the new times.
   - `Ctrl+Z` / `Ctrl+Shift+Z` for undo / redo. Progress autosaves.
5. **Preview:** check the first and last time, the new file names and any warnings, then press **Stamp**.
6. **Done:** the app shows the output folder, `<folder name> - Dayroll`, next to your photo folder. It contains only the sorted photos and `manifest.csv`. Press **Open output folder**. Your originals are now in `originals-replaced` inside the event folder, unchanged. Photos you left out stay where they were.

## After: Putting Photos Back on the Phone

1. Copy the output folder to the phone (for example into `DCIM`).
2. **Delete the old copies** of those photos from the phone, otherwise every photo appears twice.
3. If the gallery still shows old dates, restart the gallery app or the phone so it rescans.
4. If you use Google Photos: upload the new copies, then delete the old ones.

## Tips

- For future events, ask friends to send photos on WhatsApp as **Document / File** (not as photo). That keeps the real date and time.
- Photos with a weak date source (filename or file time only) are marked in the app. They are the ones most likely to be in the wrong place, so check them first.
- Keep the `originals-replaced` folder until you've checked the output in your gallery, then delete it yourself.

## Troubleshooting

- **"exiftool not found":** the app tells you how to install it for your system. Install it, then restart the app.
- **Photos show a wrong hour in the gallery:** check the timezone on the event screen (+08:00 for Malaysia).
- **"Two files would get the same time" / "slot too short":** two groups' time slots overlap, or a slot is shorter than one second per photo. Move the slots apart or make the slot longer, or press **Fit times to card order**.
- **Something went wrong during stamping:** nothing is moved unless every copy checked out. Your originals stay in place; delete the half-made output folder and try again.
- **Video date looks wrong:** report it; video dates are stored in UTC and the app is tested on this, but galleries vary.
- **The scan is slow the first time:** the AI is reading every photo. The next time the same event is opened it's instant.
- **A file is listed as "date stored in file time only":** its format can't hold a proper capture date. The order is still right in most apps.

## Use it from your phone

1. Start Dayroll on the laptop as usual. Phone and laptop must be on the same home Wi-Fi.
2. On the home screen, press **Allow my phone**. It shows an address like `http://192.168.0.230:8765/` and a 6-digit code.
3. The first time, Windows may ask about the firewall: allow it for **Private networks**.
4. On the phone, open that address in the browser and enter the code.
5. Use Dayroll as on the laptop. To pick a folder, type or paste its path on the laptop (the folder window can only open on the laptop). To move photos between groups, tap them, then "Move selected to…".
6. Laptop and phone stay in step by themselves: a change on one shows up on the other within a few seconds, with a short "Updated from your other device" note. If you change the same event on both at the same moment, the first save wins and the other device says so.
7. Press **Stop phone access** when you're done. Closing Dayroll also switches it off.

The photos never leave the laptop; the phone only shows them. Don't use this on public Wi-Fi.

## Removing an old event from the home list

On the home screen, each card under "Pick up where you left off" has a small **✕** at its top right. It asks first, then forgets that event's saved progress. It never touches your photos, your sorted `<folder> - Dayroll` folder or `originals-replaced/`. An event that is still scanning can't be removed until the scan finishes.

