# UI Design Spec v2 — Dayroll Event Sorter

The interface should feel **cute, warm and calm**, like a tidy scrapbook, not like a utility.

## Brand

The app is called **Dayroll**. Show the name in the header and use `Dayroll` as the browser tab title. Tagline (original wording, may be refined): "Your day, back in order." The Home screen shows two tool cards inside Dayroll: Event Sorter and PhotoSweep.

## Reference

Two mood-reference screenshots are included in `v2-reference-images/` (`ui-ref-1.png`, `ui-ref-2.png`). They show:
- a warm cream background with soft white cards
- a serif italic accent word inside a bold headline
- a row of small stat tiles at the top (total files, photos, videos, folders/groups, duplicates found)
- group cards with small colored icons and a preview stack of thumbnails
- a round "collage" of many thumbnails swirling in the middle while scanning, then photos flying into their group cards

Use them **for mood and layout ideas only**. Do not copy their text, branding, icons or artwork. All wording and artwork must be original.

## Visual Identity

- **Background:** cream paper `#F7F0E3`. Cards `#FFFDF8` with a soft warm shadow, 16–20 px radius.
- **Ink:** warm near-black `#2B2623`; secondary text `#7A6F66`.
- **Accents (group colors):** coral `#F2735B`, sage `#8FB996`, butter `#F4C95D`, sky `#8EC5E8`, lilac `#B9A3E3`, peach `#F6B58A`. Each group gets one accent, used for its icon, border tint and chips.
- **Type:** display = a serif with an italic style for one accent word per headline (bundle a free font such as *Fraunces* or *Instrument Serif* locally in `static/fonts/`; fall back to Georgia). Body = system sans or Inter, bundled locally. **No fonts or assets loaded from the internet** (the app is local-only). *As built:* no font files are bundled yet (getting them means a download the user hasn't approved), so the CSS uses Fraunces / Instrument Serif / Inter when installed and otherwise Georgia and Segoe UI / the system font.
- **Icons:** simple rounded line/filled icons, bundled as inline SVG.
- **Tone of microcopy:** friendly, short, a little playful, never childish. Write original lines. Examples: "Let's tidy your memories.", "Sniffing out the duplicates…", "Your photos, back in order."

## Screens

### 0. Loading
A short splash with the Dayroll mark while the app checks its tools (at least ~1 second, so it doesn't flash).

### 1. Home
Headline with one italic accent word ("Your day, back in *order*."). Two big cards: **Event Sorter** and **PhotoSweep** (opens inside the app). Below them, "Pick up where you left off" lists recent events. Small footer line: "Everything stays on this laptop. Nothing is uploaded." The header also has links to both tools.

### 2. New Event
Three numbered steps: (1) choose folder (native picker or pasted path) with "Include sub-folders"; a summary strip shows how many photos and videos were found and suggests a date as soon as the folder is picked; (2) **how to sort**: three picker cards (Look-alike moments, recommended / What's in them, needs the AI model / Existing dates, fastest) plus "Get the AI model (156 MB)", which shows the exact size and asks first; (3) event name, rough date, start, end, timezone (default +08:00). Per-group time slots on the board replace an "Add another day" button.

### 3. Scanning
- Top row of **stat tiles**: Total files, Photos, Videos, Groups found, Duplicates found, Time left.
- Center: a round **collage** of thumbnails slowly swirling; a soft progress ring around it.
- Cycling microcopy under it.
- When done, thumbnails **fly into group cards** (short animation, skippable).

### 4. Review Board (the main screen)
- **Group cards grid:** colored icon, editable name, photo count, a small preview stack, and the group's **time slot** (date, start – end). Drag to reorder groups. Menu: merge, split, change color. A "Fit times to card order" button lines the slots up in card order.
- **Open group:** a side panel on the right with a thumbnail grid; drag to reorder; drag photos onto another group card to move them; right-click / "⋯" menu: move to…, leave out, zoom. The panel is not a modal: the board and the "Final order" strip move left to make room and stay scrollable and usable, so the other groups can be checked while choosing where photos go. The open group's card is outlined and tagged "open →". Opening another group switches the panel to it; ✕ or Esc closes it.
- **Duplicates card:** side-by-side compare of each set of similar photos, suggested keeper starred; buttons "Keep both" (or "Keep all" for 3+) / "Leave the others out".
- **Final order ribbon** (pinned at the bottom): every photo in the final order as small thumbnails, with the new time under each (live preview). Hover shows the file name and date confidence. Day tabs for multi-day events. Clicking a thumbnail jumps to it.
- **Badges:** small dot on photos with a weak date source (filename / file time only).
- Autosave indicator ("Saved just now"), undo/redo buttons, big **Continue** button.

### 5. Stamp Preview
A summary card: number of photos and videos to write, first and last timestamp per day, timezone, output folder, example of 5 new file names. Warnings in friendly yellow (window too short, formats that can't hold a capture date). Buttons: **Back** and **Stamp my photos**.

### 6. Done
A progress bar while writing, then a calm celebration (subtle, not loud). Tiles: photos written, videos written, left out, warnings. Buttons: **Open output folder**, **How to put them back on my phone** (the guide steps), **Start another event**. Reminder text: where the originals are now (`originals-replaced`, unchanged) and that Dayroll never deletes anything.

### 7. PhotoSweep
Tabs **Swipe sort** / **Dedupe**. Swipe sort: one big card (the next photo peeking underneath), Delete / Maybe / Keep buttons under it, and a side panel with the count left, Undo / Back / Skip and the key help. Dedupe: folder list, Start scan with progress, then groups of look-alikes with tier badges and a starred suggested keeper.

## Interaction & Motion

- Drag and drop everywhere, **plus** a menu/keyboard alternative for every drag action.
- Animations are short (150–400 ms) and use thumbnails only, never full-size images, so they stay smooth.
- Respect `prefers-reduced-motion`: replace flying/swirling with simple fades.
- Thumbnails lazy-load; the board stays smooth with 1000 photos (virtualize long grids).
- Empty and error states are friendly and say what to do next.

## Accessibility & Layout

- Responsive: the layout follows the window size, from a phone (~360 px) to a wide laptop. No minimum width and no sideways scrolling.
  - Wide (over 820 px): as described above; the open-group panel sits beside the board and pushes it left.
  - Tablet / narrow window (820 px and under): PhotoSweep's side card moves under the swipe deck; the open-group panel covers the whole screen.
  - Phone (560 px and under): one column of group cards, smaller "Final order" strip, compact top bar, Keep / Maybe / Delete buttons share the width.
  - Touch screens (no hover): the ⋯ button on each photo is always visible, keyboard help is hidden, and help text says "tap" and points to "Move selected to…" because drag-and-drop and double-click don't work on touch.
- Text contrast at least WCAG AA on the cream background; don't rely on color alone for group identity (icon + name too).
- All controls reachable by keyboard; visible focus ring.
- Alt text uses file names.
