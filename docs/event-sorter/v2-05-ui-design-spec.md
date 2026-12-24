# UI Design Spec v2 — Dayroll Event Sorter

The interface should feel **cute, warm and calm**, like a tidy scrapbook, not like a utility.

## Brand

The app is called **Dayroll**. Show the name in the header and use `Dayroll` as the browser tab title. Tagline (original wording, may be refined): "Your day, back in order." The Home screen shows two tool cards inside Dayroll: Event Sorter and Swipe Sweep.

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
- **Type:** display = a serif with an italic style for one accent word per headline (bundle a free font such as *Fraunces* or *Instrument Serif* locally in `static/fonts/`; fall back to Georgia). Body = system sans or Inter, bundled locally. **No fonts or assets loaded from the internet** (the app is local-only).
- **Icons:** simple rounded line/filled icons, bundled as inline SVG.
- **Tone of microcopy:** friendly, short, a little playful, never childish. Write original lines. Examples: "Let's tidy your memories.", "Sniffing out the duplicates…", "Your photos, back in order."

## Screens

### 1. Home
Headline with one italic accent word. Two big cards: **Event Sorter** (active) and **Swipe Sweep** (opens the original `photosweep.html`). Small footer line: "Everything stays on this laptop."

### 2. New Event
Steps in one card: choose folder → event name → day(s) with date, start time, end time → timezone (default +08:00). "Add another day" button for weekend trips. A summary strip shows how many photos and videos were found as soon as the folder is picked.

### 3. Scanning
- Top row of **stat tiles**: Total files, Photos, Videos, Groups found, Duplicates found, Time left.
- Center: a round **collage** of thumbnails slowly swirling; a soft progress ring around it.
- Cycling microcopy under it.
- When done, thumbnails **fly into group cards** (short animation, skippable).

### 4. Review Board (the main screen)
- **Group cards grid:** colored icon, editable name, photo count, a small preview stack. Drag to reorder groups. Menu: merge, split, change color.
- **Open group:** a drawer with a thumbnail grid; drag to reorder; drag photos onto another group card to move them; right-click / "⋯" menu: move to…, leave out, zoom.
- **Duplicates card:** side-by-side compare of two similar photos; buttons "Keep both" / "Leave one out".
- **Final order ribbon** (pinned at the bottom): every photo in the final order as small thumbnails, with the new time under each (live preview). Hover shows the file name and date confidence. Day tabs for multi-day events. Clicking a thumbnail jumps to it.
- **Badges:** small dot on photos with a weak date source (filename / file time only).
- Autosave indicator ("Saved just now"), undo/redo buttons, big **Continue** button.

### 5. Stamp Preview
A summary card: number of photos and videos to write, first and last timestamp per day, timezone, output folder, example of 5 new file names. Warnings in friendly yellow (window too short, formats that can't hold a capture date). Buttons: **Back** and **Stamp my photos**.

### 6. Done
A progress bar while writing, then a calm celebration (subtle, not loud). Tiles: photos written, videos written, left out, warnings. Buttons: **Open output folder**, **How to put them back on my phone** (the guide steps), **Start another event**. Reminder text: "Your originals were not touched."

## Interaction & Motion

- Drag and drop everywhere, **plus** a menu/keyboard alternative for every drag action.
- Animations are short (150–400 ms) and use thumbnails only, never full-size images, so they stay smooth.
- Respect `prefers-reduced-motion`: replace flying/swirling with simple fades.
- Thumbnails lazy-load; the board stays smooth with 1000 photos (virtualize long grids).
- Empty and error states are friendly and say what to do next.

## Accessibility & Layout

- Desktop-first, minimum width ~1100 px; no mobile layout needed.
- Text contrast at least WCAG AA on the cream background; don't rely on color alone for group identity (icon + name too).
- All controls reachable by keyboard; visible focus ring.
- Alt text uses file names.
