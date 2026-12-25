// Home: pick a tool. Event Sorter (main) or PhotoSweep (swipe & dedupe).
import { ACCENTS, api, h, mount, plural, title } from "./lib.js";

function polaroids(colors, spots) {
  return colors.map((c, i) => h("span.polaroid", {
    style: { right: `${spots[i][0]}px`, bottom: `${spots[i][1]}px`, transform: `rotate(${spots[i][2]}deg)` },
  }, h("i", { style: { background: `linear-gradient(160deg, ${c}, #fff 140%)` } })));
}

function toolCard(href, cls, tag, heading, accent, text, art) {
  return h(`a.tool.${cls}`, { href },
    h("span.tag", { text: tag }),
    h("h2", {}, heading, h("em", { text: accent })),
    h("p.muted", { text }),
    h("span.go", {}, "Open", " →"),
    art);
}

function resumeLink(event) {
  const where = event.status === "stamped" ? "done" : event.status === "review" ? "board" : null;
  if (!where) return null;
  return h("a.recent-item", { href: `#/sorter/${where}/${event.id}` },
    h("strong", { text: event.name }),
    h("span.small.muted", { text: `${plural(event.files, "file")} · ${event.status === "stamped" ? "finished" : "in review"}` }));
}

export async function renderHome(app) {
  const warning = app.status && !app.status.exiftool
    ? h("div.warn", {}, "exiftool isn't installed, so Event Sorter can't write dates yet. ", app.status.exiftool_help)
    : null;
  const recent = h("section.recent.hidden");
  mount(
    h("section.hero", {},
      title("h1", "Your day, back in ", "order", "."),
      h("p.muted", { text: "Let's tidy your memories. What would you like to do today?" })),
    warning,
    h("div.tools", {},
      toolCard("#/sorter/new", "tool-sorter", "Event Sorter", "Put an event back in ", "order",
        "Group photos from one day or trip, give each group its time, and Dayroll fixes every date and name so your gallery tells the story right.",
        polaroids([ACCENTS.coral, ACCENTS.butter, ACCENTS.sage], [[150, 40, -9], [80, 58, 4], [14, 34, 11]])),
      toolCard("#/sweep", "tool-sweep", "PhotoSweep", "Swipe the ", "clutter",
        "Keep, delete or maybe, one photo at a time. Or let Dedupe find the copies hiding across your folders.",
        polaroids([ACCENTS.sky, ACCENTS.lilac, ACCENTS.peach], [[120, 36, -12], [60, 50, 2], [6, 30, 14]]))),
    recent,
    h("p.footnote", { text: "Everything stays on this laptop. Nothing is uploaded." }),
  );
  try {
    const items = (await api.get("/api/events")).map(resumeLink).filter(Boolean).slice(0, 6);
    if (items.length) {
      recent.replaceChildren(h("h3", { text: "Pick up where you left off" }), h("div.recent-list", {}, items));
      recent.classList.remove("hidden");
    }
  } catch {
    /* the list is a nice-to-have; the home page works without it */
  }
}
