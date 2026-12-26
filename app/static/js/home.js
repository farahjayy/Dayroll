// Home: pick a tool. Event Sorter (main) or PhotoSweep (swipe & dedupe).
import { ACCENTS, api, confirmDialog, device, h, mount, plural, showError, title, toast } from "./lib.js";

const RECENT_POLL_MS = 4000;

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

function resumeLink(event, onRemoved) {
  const where = event.status === "stamped" ? "done" : event.status === "review" ? "board" : null;
  if (!where) return null;
  const remove = async () => {
    const sure = await confirmDialog(`Remove “${event.name}” from this list?`,
      ["This only forgets Dayroll's saved progress for this event.",
       "Your photos, your sorted folder and originals-replaced are not touched."], "Remove", "Keep");
    if (!sure) return;
    try {
      await api.delete(`/api/events/${event.id}`);
      toast("Removed from the list.");
      onRemoved();
    } catch (err) { showError(err); }
  };
  return h("div.recent-card", {},
    h("a.recent-item", { href: `#/sorter/${where}/${event.id}` },
      h("strong", { text: event.name }),
      h("span.small.muted", { text: `${plural(event.files, "file")} · ${event.status === "stamped" ? "finished" : "in review"}` })),
    h("button.recent-x", { type: "button", title: "Remove from this list", "aria-label": `Remove ${event.name} from this list`,
      onclick: remove }, "✕"));
}

// "Allow my phone": switch on Wi-Fi access, show the address and the 6-digit code. Laptop only.
function phonePanel() {
  const panel = h("section.phone-panel");
  const draw = (state) => {
    const toggle = h("button.btn.btn-ghost", { type: "button", onclick: () => change(state.enabled ? "disable" : "enable") },
      state.enabled ? "Stop phone access" : "Allow my phone");
    panel.replaceChildren(toggle, ...(state.enabled ? [
      h("span.small.muted", { text: state.url ? `On your phone (same Wi-Fi), open ${state.url} and enter` : "Phone access is on, but no address was found. Enter" }),
      h("span.phone-code", { text: state.code }),
      h("span.small.muted", { text: state.phones ? `${plural(state.phones, "phone")} connected` : "" }),
    ] : [h("span.small.muted", { text: "Use Dayroll from your phone over your home Wi-Fi. Photos stay on the laptop." })]));
  };
  const change = async (action) => {
    try { draw(await api.post(`/api/phone/${action}`)); } catch (err) { showError(err); }
  };
  api.get("/api/phone").then(draw).catch(() => {});
  return panel;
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
    device.remote ? null : phonePanel(),
    h("p.footnote", { text: "Everything stays on this laptop. Nothing is uploaded." }),
  );
  // Events started or finished on another device show up here by themselves.
  let lastShown = "";
  async function loadRecent() {
    try {
      const events = await api.get("/api/events");
      const key = JSON.stringify(events.map((e) => [e.id, e.status, e.name, e.files]));
      if (key === lastShown) return;
      lastShown = key;
      const items = events.map((e) => resumeLink(e, () => { lastShown = ""; loadRecent(); })).filter(Boolean).slice(0, 6);
      recent.classList.toggle("hidden", !items.length);
      if (items.length) recent.replaceChildren(h("h3", { text: "Pick up where you left off" }), h("div.recent-list", {}, items));
    } catch {
      /* the list is a nice-to-have; the home page works without it */
    }
  }
  await loadRecent();
  const timer = setInterval(() => { if (!document.hidden) loadRecent(); }, RECENT_POLL_MS);
  app.cleanup = () => clearInterval(timer);
}
