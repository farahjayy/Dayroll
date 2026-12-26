// PhotoSweep inside Dayroll: Sort (swipe keep / delete / maybe) and Dedupe (find copies across folders).
// Every swipe is a real move into keep/ delete/ maybe/ inside the chosen folder. Nothing is ever deleted.
import { api, confirmDialog, device, h, mount, plural, showError, thumbUrl, title, toast, waitForJob } from "./lib.js";

const SWIPE_DISTANCE = 120;
const sortState = { session: null, current: 0, sortedThisBatch: 0 };
const dedupeState = { folders: [], result: null, keep: {} };
let busy = false;

function folderPicker(onPath, buttonText) {
  const input = h("input", { type: "text", placeholder: "…or paste a folder path", style: { flex: "1", minWidth: "min(280px, 100%)" } });
  const browse = device.remote ? null : h("button.btn.btn-primary", { type: "button", onclick: async () => {
    try {
      const { path } = await api.post("/api/pick-folder");
      if (path) onPath(path);
    } catch (err) { showError(err); }
  } }, buttonText);
  return h("div.row", {},
    browse,
    input,
    h("button.btn.btn-ghost", { type: "button", onclick: () => input.value.trim() && onPath(input.value.trim()) }, "Use"));
}

// ---------------------------------------------------------------- Sort mode

function remaining(s) { return s.files.length - Object.keys(s.placed).length; }
function isPlaced(s, i) { return String(i) in s.placed; }
function nextUnplaced(s, from, direction = 1) {
  for (let i = from; i >= 0 && i < s.files.length; i += direction) if (!isPlaced(s, i)) return i;
  return -1;
}

function mediaFor(s, index) {
  const file = s.files[index];
  const src = `/api/sweep/${s.id}/media/${index}`;
  return file.video ? h("video", { src, controls: true, muted: true, preload: "metadata" })
    : h("img", { src, alt: file.name, draggable: "false" });
}

function renderPickSort(pane) {
  pane.replaceChildren(h("div.card", {},
    h("h2", { text: "Choose a folder to sweep" }),
    h("p.muted", { text: "Dayroll shows its photos one at a time. Swipe right to keep, left to delete, up or down for maybe. Files move into keep/, delete/ and maybe/ folders right away. delete/ is only a holding folder: you empty it yourself." }),
    folderPicker(async (path) => {
      try {
        sortState.session = await api.post("/api/sweep/open", { path });
        sortState.current = nextUnplaced(sortState.session, 0);
        sortState.sortedThisBatch = 0;
        renderSortPane(pane);
      } catch (err) { showError(err); }
    }, "Choose folder…")));
}

function renderAllSwept(pane, s) {
  pane.replaceChildren(h("div.card", {},
    title("h2", "All ", "swept", "!"),
    h("p.muted", { text: `Every photo in ${s.folder} is sorted. Look through delete/ and empty it when you're sure.` }),
    h("div.row", {},
      h("button.btn.btn-primary", { type: "button", onclick: () => api.post(`/api/sweep/${s.id}/open-folder`).catch(showError) }, "Open folder"),
      h("button.btn", { type: "button", onclick: () => undo(pane) }, "↶ Undo last"),
      h("button.btn.btn-ghost", { type: "button", onclick: () => { sortState.session = null; renderSortPane(pane); } }, "Sweep another folder"))));
}

function renderSortPane(pane) {
  const s = sortState.session;
  if (!s) { renderPickSort(pane); return; }
  if (remaining(s) === 0 || sortState.current < 0) { renderAllSwept(pane, s); return; }
  const index = sortState.current;
  const under = nextUnplaced(s, index + 1);
  const card = h("div.swipe-card", { tabindex: "0", "aria-label": `${s.files[index].name}. Arrow keys sort it.` },
    mediaFor(s, index), h("span.name", { text: s.files[index].name }),
    h("span.stamp-label.keep", { text: "Keep" }), h("span.stamp-label.delete", { text: "Delete" }),
    h("span.stamp-label.maybe", { text: "Maybe" }));
  const deck = h("div.deck", {}, under >= 0 ? h("div.swipe-card.under", { "aria-hidden": "true" }, mediaFor(s, under)) : null, card);
  pane.replaceChildren(h("div.sweep-stage", {},
    h("div", {}, deck,
      h("div.choice-row", {},
        h("button.btn.btn-del", { type: "button", onclick: () => decide(pane, "delete") }, "← Delete"),
        h("button.btn.btn-maybe", { type: "button", onclick: () => decide(pane, "maybe") }, "↑ Maybe"),
        h("button.btn.btn-keep", { type: "button", onclick: () => decide(pane, "keep") }, "Keep →"))),
    h("aside.sweep-side", {},
      h("div.card", {},
        h("div.counter", { text: String(remaining(s)) }), h("p.muted", { text: `of ${plural(s.files.length, "file")} left` }),
        h("div.row", {},
          h("button.btn.btn-small", { type: "button", onclick: () => undo(pane) }, "↶ Undo"),
          h("button.btn.btn-small", { type: "button", onclick: () => step(pane, -1) }, "Back"),
          h("button.btn.btn-small", { type: "button", onclick: () => step(pane, 1) }, "Skip")),
        h("div.key-help", {},
          h("kbd", { text: "→" }), h("span", { text: "Keep" }),
          h("kbd", { text: "←" }), h("span", { text: "Delete (holding folder)" }),
          h("kbd", { text: "↑ ↓" }), h("span", { text: "Maybe" }),
          h("kbd", { text: "Ctrl Z" }), h("span", { text: "Undo" })),
        h("p.small.muted", { style: { marginTop: "12px", wordBreak: "break-all" }, text: s.folder })),
      h("button.btn.btn-ghost.btn-small", { type: "button", style: { marginTop: "12px" },
        onclick: () => { sortState.session = null; renderSortPane(pane); } }, "Choose a different folder"))));
  wireSwipe(card, pane);
}

function wireSwipe(card, pane) {
  let start = null;
  const labels = Object.fromEntries(["keep", "delete", "maybe"].map((k) => [k, card.querySelector(`.stamp-label.${k}`)]));
  card.addEventListener("pointerdown", (e) => {
    if (e.target.tagName === "VIDEO") return;
    start = { x: e.clientX, y: e.clientY };
    card.setPointerCapture(e.pointerId);
    card.classList.add("dragging");
  });
  card.addEventListener("pointermove", (e) => {
    if (!start) return;
    const dx = e.clientX - start.x;
    const dy = e.clientY - start.y;
    card.style.transform = `translate(${dx}px, ${dy}px) rotate(${dx / 20}deg)`;
    labels.keep.style.opacity = Math.max(0, dx / SWIPE_DISTANCE);
    labels.delete.style.opacity = Math.max(0, -dx / SWIPE_DISTANCE);
    labels.maybe.style.opacity = Math.abs(dy) > Math.abs(dx) ? Math.abs(dy) / SWIPE_DISTANCE : 0;
  });
  const finish = (e) => {
    if (!start) return;
    const dx = e.clientX - start.x;
    const dy = e.clientY - start.y;
    start = null;
    card.classList.remove("dragging");
    const horizontal = Math.abs(dx) >= SWIPE_DISTANCE && Math.abs(dx) >= Math.abs(dy);
    const choice = horizontal ? (dx > 0 ? "keep" : "delete") : Math.abs(dy) >= SWIPE_DISTANCE ? "maybe" : null;
    if (choice) { decide(pane, choice, dx, dy); return; }
    card.style.transform = "";
    Object.values(labels).forEach((l) => { l.style.opacity = 0; });
  };
  card.addEventListener("pointerup", finish);
  card.addEventListener("pointercancel", finish);
}

async function askNextBatch(s) {
  sortState.sortedThisBatch = 0;
  const more = await confirmDialog("Batch done!", `You've sorted ${s.batch} photos. ${remaining(s)} are left. Keep going?`,
    `Load next ${Math.min(s.batch, remaining(s))}`, "Stop for now");
  if (!more) {
    toast("Your progress is already saved in the folders. Come back any time.");
    location.hash = "#/";
  }
  return more;
}

async function decide(pane, target, dx = 0, dy = 0) {
  const s = sortState.session;
  if (busy || !s || sortState.current < 0) return;
  busy = true;
  const card = pane.querySelector(".swipe-card:not(.under)");
  if (card) {
    const x = target === "keep" ? 900 : target === "delete" ? -900 : dx;
    const y = target === "maybe" ? (dy > 0 ? 700 : -700) : dy;
    card.style.transform = `translate(${x}px, ${y}px) rotate(${x / 30}deg)`;
    card.style.opacity = "0";
  }
  let stay = true;
  try {
    await api.post(`/api/sweep/${s.id}/move`, { index: sortState.current, target });
    s.placed[String(sortState.current)] = target;
    const after = nextUnplaced(s, sortState.current + 1);
    sortState.current = after >= 0 ? after : nextUnplaced(s, 0);
    sortState.sortedThisBatch += 1;
    if (sortState.sortedThisBatch >= s.batch && remaining(s) > 0) stay = await askNextBatch(s);
  } catch (err) { showError(err); }
  finally { busy = false; }
  if (stay) renderSortPane(pane);
}

async function undo(pane) {
  const s = sortState.session;
  if (!s || busy) return;
  try {
    const result = await api.post(`/api/sweep/${s.id}/undo`);
    delete s.placed[String(result.index)];
    sortState.current = result.index;
    sortState.sortedThisBatch = Math.max(0, sortState.sortedThisBatch - 1);
    toast("Undone. The photo is back.");
  } catch (err) { showError(err); }
  renderSortPane(pane);
}

function step(pane, direction) {
  const s = sortState.session;
  const next = nextUnplaced(s, sortState.current + direction, direction);
  if (next >= 0) { sortState.current = next; renderSortPane(pane); return; }
  toast(direction > 0 ? "That's the last one." : "That's the first one.");
}

// ---------------------------------------------------------------- Dedupe mode

function renderDedupePane(pane) {
  const list = h("ul.folder-list", {}, dedupeState.folders.map((f, i) => h("li", {},
    h("span.path", { style: { flex: "1" }, text: f }),
    h("button.btn-icon", { type: "button", "aria-label": `Remove ${f}`, text: "✕", onclick: () => {
      dedupeState.folders = dedupeState.folders.filter((_, j) => j !== i);
      renderDedupePane(pane);
    } }))));
  const progress = h("div.hidden", {}, h("div.progress", {}, h("i")), h("p.small.muted", { "aria-live": "polite" }));
  const start = h("button.btn.btn-primary", { type: "button", disabled: !dedupeState.folders.length,
    onclick: () => scan(pane, start, progress) }, "Start scan");
  pane.replaceChildren(
    h("div.card", {},
      h("h2", { text: "Find duplicates across folders" }),
      h("p.muted", { text: "Add one or more folders (for example one per Google Photos export). Dayroll finds exact copies, resized copies and trimmed screenshots, and suggests the best one to keep." }),
      folderPicker((path) => {
        if (!dedupeState.folders.includes(path)) dedupeState.folders = [...dedupeState.folders, path];
        renderDedupePane(pane);
      }, "Add folder…"),
      list, progress, h("div.actions", {}, start)),
    dedupeState.result ? dupeResults(pane) : null);
}

async function scan(pane, start, progress) {
  start.disabled = true;
  progress.classList.remove("hidden");
  const bar = progress.querySelector("i");
  const label = progress.querySelector("p");
  try {
    const { job } = await api.post("/api/dedupe/scan", { folders: dedupeState.folders });
    dedupeState.result = await waitForJob(job, (j) => {
      bar.style.width = `${j.total ? Math.round((100 * j.done) / j.total) : 3}%`;
      label.textContent = `${j.phase}… ${j.total ? `${j.done} of ${j.total}` : ""}`;
    });
    dedupeState.keep = Object.fromEntries(dedupeState.result.groups.map((g, i) => [i, g.suggested]));
  } catch (err) { showError(err); }
  renderDedupePane(pane);
}

const TIER_NAMES = { exact: "Exact", high: "High confidence", possible: "Possible match" };

function dupeGroup(pane, r, g, gi) {
  const items = g.items.map((it) => h("button.dupe-item", {
    type: "button", disabled: Boolean(g.done), "aria-pressed": String(dedupeState.keep[gi] === it.id),
    onclick: () => { dedupeState.keep[gi] = it.id; renderDedupePane(pane); },
  }, h("img", { src: thumbUrl(it.sha1), alt: it.name, loading: "lazy" }),
  h("div.meta", {}, h("span.tier", { class: it.tier, text: TIER_NAMES[it.tier] }), h("br"),
    it.name, it.width ? ` · ${it.width}×${it.height}` : "",
    it.id === g.suggested ? h("div", { text: "★ suggested keeper" }) : null)));
  const confirm = h("button.btn.btn-small", { type: "button", onclick: async () => {
    try {
      const res = await api.post(`/api/dedupe/${r.session}/confirm`, { group: gi, keep: dedupeState.keep[gi] });
      r.groups[gi] = { ...g, done: true };
      toast(`Moved ${plural(res.moved, "copy", "copies")} into delete/.`);
    } catch (err) { showError(err); }
    renderDedupePane(pane);
  } }, `Keep the selected one, move ${plural(g.items.length - 1, "other")} to delete/`);
  return h("section.dupe-group.dup-set", { class: g.done ? "done" : "" },
    h("div.dupe-items", {}, items),
    g.done ? h("p.small.muted", { text: "Done. The others are in delete/." }) : confirm);
}

function dupeResults(pane) {
  const r = dedupeState.result;
  if (!r.groups.length) {
    return h("div.card", {}, title("h2", "No duplicates ", "found", "."), h("p.muted", { text: `Checked ${plural(r.count, "photo")}.` }));
  }
  const open = r.groups.filter((g) => !g.done).length;
  return h("div.card", {},
    h("h2", { text: `${plural(r.groups.length, "group")} of look-alikes` }),
    h("p.muted", { text: `${open} still to check. Click the photo you want to keep, then confirm. The others move into a delete/ folder inside their own folder.` }),
    r.groups.map((g, gi) => dupeGroup(pane, r, g, gi)));
}

// ---------------------------------------------------------------- page

export function renderSweep(app, mode) {
  const pane = h("div");
  const tab = (id, text) => h("button", { type: "button", role: "tab", "aria-selected": String(mode === id),
    onclick: () => { location.hash = `#/sweep/${id}`; } }, text);
  mount(title("h1", "Photo", "Sweep", ""),
    h("p.muted", { text: "Tidy a messy camera roll. Nothing is ever deleted: the delete/ folder waits for you to empty it." }),
    h("div.tabs", { role: "tablist" }, tab("sort", "Swipe sort"), tab("dedupe", "Dedupe")),
    pane);
  if (mode === "dedupe") { renderDedupePane(pane); return; }
  renderSortPane(pane);
  const keys = (e) => {
    const typing = e.target instanceof Element && e.target.matches("input, textarea, select");
    if (!sortState.session || typing || document.querySelector("dialog[open]")) return;
    const map = { ArrowRight: "keep", ArrowLeft: "delete", ArrowUp: "maybe", ArrowDown: "maybe" };
    if (map[e.key]) { e.preventDefault(); decide(pane, map[e.key]); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); undo(pane); }
  };
  document.addEventListener("keydown", keys);
  app.cleanup = () => document.removeEventListener("keydown", keys);
}
