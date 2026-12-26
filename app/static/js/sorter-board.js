// Review board: group cards with time slots, drag & drop, undo/redo, autosave, live final-order ribbon.
import {
  ACCENTS, api, clockOf, closeMenu, h, icon, isTouchScreen, mount, niceDate, plural, popupMenu, showError, thumbUrl, title, toast,
} from "./lib.js";
import { watchBoard } from "./sorter-sync.js";
import { closeDrawer, openDrawer, openDuplicates, refreshDrawer } from "./sorter-drawer.js";

const SAVE_DELAY_MS = 600;
const HISTORY_LIMIT = 100;
const COLORS = Object.keys(ACCENTS);
const DAY_SECONDS = 86400;
const NEW_SLOT_SECONDS = 1800;

const toSeconds = (t) => { const [hh, mm, ss = 0] = t.split(":").map(Number); return hh * 3600 + mm * 60 + ss; };
const fromSeconds = (s) => {
  const v = ((Math.round(s) % DAY_SECONDS) + DAY_SECONDS) % DAY_SECONDS;
  return [Math.floor(v / 3600), Math.floor((v % 3600) / 60), v % 60].map((n) => String(n).padStart(2, "0")).join(":");
};
const fullTime = (t) => (t.length === 5 ? `${t}:00` : t);
const newGroupId = () => `g${Math.random().toString(36).slice(2, 10)}`;

// ---------------------------------------------------------------- pure board operations

export function moveFiles(groups, ids, targetId, beforeId = null) {
  const drop = new Set(ids);
  return groups.map((g) => {
    const files = g.file_ids.filter((id) => !drop.has(id));
    if (g.id !== targetId) return files.length === g.file_ids.length ? g : { ...g, file_ids: files };
    const at = beforeId && !drop.has(beforeId) ? files.indexOf(beforeId) : -1;
    files.splice(at < 0 ? files.length : at, 0, ...ids);
    return { ...g, file_ids: files };
  });
}

function moveItem(list, index, delta) {
  const to = index + delta;
  if (to < 0 || to >= list.length) return list;
  const copy = [...list];
  const [item] = copy.splice(index, 1);
  copy.splice(to, 0, item);
  return copy;
}

// Re-spread slots back to back in card order, per date, keeping each date's overall window.
export function fitTimes(groups, leftOut) {
  const weight = (g) => Math.max(1, g.file_ids.filter((id) => !leftOut.has(id)).length);
  const dates = {};
  groups.forEach((g) => {
    const s = toSeconds(g.slot.start);
    let e = toSeconds(g.slot.end);
    if (e < s) e += DAY_SECONDS;
    const w = (dates[g.slot.date] ||= { start: Infinity, end: -Infinity, total: 0 });
    w.start = Math.min(w.start, s);
    w.end = Math.max(w.end, e);
    w.total += weight(g);
  });
  // Slot ends are inclusive, so each slot starts one second after the previous one ends.
  const lastIndex = {};
  groups.forEach((g, i) => { lastIndex[g.slot.date] = i; });
  const cursor = Object.fromEntries(Object.entries(dates).map(([d, w]) => [d, { at: w.start, done: 0 }]));
  return groups.map((g, i) => {
    const w = dates[g.slot.date];
    const c = cursor[g.slot.date];
    const begin = c.at;
    const done = c.done + weight(g);
    const finish = i === lastIndex[g.slot.date] ? w.end : w.start + Math.floor(((w.end - w.start) * done) / w.total);
    cursor[g.slot.date] = { at: finish + 1, done };
    return { ...g, slot: { ...g.slot, start: fromSeconds(begin), end: fromSeconds(finish) } };
  });
}

// ---------------------------------------------------------------- board controller

function createBoard(event) {
  const b = {
    event,
    revision: event.revision ?? 0,
    files: Object.fromEntries(event.files.map((f) => [f.id, f])),
    groups: event.groups,
    leftOut: new Set(event.left_out),
    history: [],
    future: [],
    reviewedDuplicates: new Set(),
    preview: null,
  };
  // Take a newer version of the board saved from another device. Undo history can't span it.
  b.adopt = (fresh) => {
    b.event = { ...b.event, timezone: fresh.timezone };
    b.revision = fresh.revision ?? 0;
    b.groups = fresh.groups;
    b.leftOut = new Set(fresh.left_out);
    b.history = [];
    b.future = [];
  };
  b.snapshot = () => ({ groups: b.groups, leftOut: [...b.leftOut] });
  b.restore = (snap) => { b.groups = snap.groups; b.leftOut = new Set(snap.leftOut); };
  b.commit = (groups, leftOut = b.leftOut) => {
    b.history.push(b.snapshot());
    if (b.history.length > HISTORY_LIMIT) b.history.shift();
    b.future = [];
    b.groups = groups;
    b.leftOut = new Set(leftOut);
    b.changed();
  };
  b.undo = () => { if (!b.history.length) return; b.future.push(b.snapshot()); b.restore(b.history.pop()); b.changed(); };
  b.redo = () => { if (!b.future.length) return; b.history.push(b.snapshot()); b.restore(b.future.pop()); b.changed(); };
  b.group = (id) => b.groups.find((g) => g.id === id);
  b.groupOf = (fileId) => b.groups.find((g) => g.file_ids.includes(fileId));
  b.moveFiles = (ids, targetId, beforeId) => b.commit(moveFiles(b.groups, ids, targetId, beforeId));
  b.setLeftOut = (ids, value) => {
    const next = new Set(b.leftOut);
    ids.forEach((id) => (value ? next.add(id) : next.delete(id)));
    b.commit(b.groups, next);
  };
  b.updateGroup = (id, patch) => b.commit(b.groups.map((g) => (g.id === id ? { ...g, ...patch } : g)));
  b.newGroup = (ids = [], patch = {}) => {
    const last = b.groups[b.groups.length - 1];
    const start = last ? toSeconds(last.slot.end) : toSeconds(fullTime(b.event.day.start));
    const group = {
      id: newGroupId(), name: "New group", icon: "spark", color: COLORS[b.groups.length % COLORS.length], file_ids: [],
      slot: { date: last ? last.slot.date : b.event.day.date, start: fromSeconds(start), end: fromSeconds(start + NEW_SLOT_SECONDS) },
      ...patch,
    };
    b.commit(moveFiles([...b.groups, group], ids, group.id));
    return group.id;
  };
  return b;
}

// ---------------------------------------------------------------- saving & preview

function makeSaver(b, status, onClash) {
  let timer = null;
  let pending = null;
  const save = () => {
    timer = null;
    status.textContent = "Saving…";
    const board = { groups: b.groups, left_out: [...b.leftOut], timezone: b.event.timezone, revision: b.revision };
    const request = api.put(`/api/events/${b.event.id}/board`, board)
      .then(async (saved) => {
        b.revision = saved.revision;
        status.textContent = "Saved just now";
        b.preview = await api.post(`/api/events/${b.event.id}/preview`);
        b.renderRibbon();
      })
      .catch(async (err) => {
        status.textContent = "Not saved";
        if (err.status === 409) { pending = null; await onClash(); status.textContent = "Saved"; } else showError(err);
      });
    pending = request;
    request.finally(() => { if (pending === request) pending = null; });
    return request;
  };
  return {
    idle: () => !timer && !pending,
    soon: () => { clearTimeout(timer); status.textContent = "Unsaved changes…"; timer = setTimeout(save, SAVE_DELAY_MS); },
    now: async () => { if (timer) { clearTimeout(timer); await save(); } else if (pending) await pending; },
    first: save,
  };
}

// ---------------------------------------------------------------- rendering

function thumbImg(file) {
  return file?.thumb ? h("img", { src: thumbUrl(file.sha1), alt: file.name, loading: "lazy" })
    : h("span.ph", { text: file?.kind === "video" ? "video" : "no preview" });
}

function slotEditor(b, g) {
  const input = (type, field) => h("input", {
    type, value: g.slot[field], step: type === "time" ? "1" : undefined, "aria-label": `${g.name} ${field}`,
    onchange: (e) => {
      if (!e.target.value) return;
      const value = type === "time" ? fullTime(e.target.value) : e.target.value;
      b.updateGroup(g.id, { slot: { ...g.slot, [field]: value } });
    },
  });
  return h("div.slot", { title: "This group's photos are spread evenly from start to end" },
    input("date", "date"), input("time", "start"), h("span.dash", { text: "–" }), input("time", "end"));
}

function groupMenu(b, g, index, anchor) {
  const swatches = h("div.swatches", {}, COLORS.map((c) => h("button", {
    type: "button", title: c, "aria-label": `Colour ${c}`, style: { background: ACCENTS[c] },
    onclick: () => { closeMenu(); b.updateGroup(g.id, { color: c }); },
  })));
  const merges = b.groups.filter((o) => o.id !== g.id).slice(0, 10).map((o) => ({
    label: `Merge into “${o.name}”`,
    run: () => {
      b.commit(moveFiles(b.groups, g.file_ids, o.id).filter((x) => x.id !== g.id));
      toast(`Merged into ${o.name}.`);
    },
  }));
  popupMenu(anchor, [
    { label: "Open group", run: () => openDrawer(b, g.id) },
    { label: "Move card earlier", run: () => b.commit(moveItem(b.groups, index, -1)) },
    { label: "Move card later", run: () => b.commit(moveItem(b.groups, index, 1)) },
    "-",
    ...merges,
    { label: "Split in half", run: () => {
      if (g.file_ids.length < 2) { toast("Needs at least two photos to split."); return; }
      b.newGroup(g.file_ids.slice(Math.ceil(g.file_ids.length / 2)), { name: `${g.name} (2)`, color: g.color, icon: g.icon });
    } },
    g.file_ids.length === 0 ? { label: "Remove empty group", run: () => b.commit(b.groups.filter((x) => x.id !== g.id)) } : null,
    "-",
    swatches,
  ].filter(Boolean));
}

function groupCard(b, g, index) {
  const files = g.file_ids.map((id) => b.files[id]);
  const kept = g.file_ids.filter((id) => !b.leftOut.has(id)).length;
  const weak = files.filter((f) => f.weak).length;
  const card = h("article.group", { class: g.color, draggable: "true", "data-group": g.id, "aria-label": `${g.name}, ${plural(kept, "photo")}` });
  const more = h("button.btn-icon", { type: "button", "aria-label": `More options for ${g.name}`, text: "⋯",
    onclick: () => groupMenu(b, g, index, more) });
  card.append(
    h("div.group-head", {},
      h("span.group-icon", { title: "Drag the card to reorder" }, icon(g.icon, 22)),
      h("input.group-name", { type: "text", value: g.name, maxLength: 80, "aria-label": "Group name",
        onchange: (e) => b.updateGroup(g.id, { name: e.target.value.trim() || "Untitled" }),
        onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); } }),
      more),
    h("button.stack", { type: "button", "aria-label": `Open ${g.name}`, onclick: () => openDrawer(b, g.id) },
      files.length ? files.slice(0, 3).map(thumbImg) : h("span.empty", { text: "Drop photos here" })),
    slotEditor(b, g),
    h("div.group-foot", {},
      h("span.group-count", { text: plural(kept, "photo") + (kept < files.length ? ` · ${files.length - kept} left out` : "") }),
      weak ? h("span.chip.butter.small", { title: "Dates come from the file name or file time only", text: `${weak} unsure` }) : null,
      h("span.spacer"),
      h("button.btn.btn-small.btn-ghost", { type: "button", onclick: () => openDrawer(b, g.id) }, "Open")));
  wireGroupDrag(b, card, g, index);
  return card;
}

function wireGroupDrag(b, card, g, index) {
  card.addEventListener("dragstart", (e) => {
    if (e.target !== card) return;
    e.dataTransfer.setData("dayroll/group", String(index));
    e.dataTransfer.effectAllowed = "move";
    card.classList.add("dragging");
  });
  card.addEventListener("dragend", () => card.classList.remove("dragging"));
  card.addEventListener("dragover", (e) => {
    const types = e.dataTransfer.types;
    if (types.includes("dayroll/files") || types.includes("dayroll/group")) {
      e.preventDefault();
      card.classList.add("drop-target");
    }
  });
  card.addEventListener("dragleave", () => card.classList.remove("drop-target"));
  card.addEventListener("drop", (e) => {
    e.preventDefault();
    card.classList.remove("drop-target");
    const files = e.dataTransfer.getData("dayroll/files");
    if (files) {
      const ids = JSON.parse(files);
      b.moveFiles(ids, g.id);
      toast(`Moved ${plural(ids.length, "photo")} to ${g.name}.`);
      return;
    }
    const from = Number(e.dataTransfer.getData("dayroll/group"));
    if (Number.isInteger(from) && from !== index) {
      const copy = [...b.groups];
      const [moved] = copy.splice(from, 1);
      copy.splice(index, 0, moved);
      b.commit(copy);
    }
  });
}

function duplicatesCard(b) {
  const open = b.event.duplicates.filter((set) => !b.reviewedDuplicates.has(set.join()));
  if (!open.length) return null;
  return h("article.group.dup-card", {},
    h("div.group-head", {}, h("span.group-icon", {}, icon("copies", 22)), h("h3", { style: { margin: 0 }, text: "Possible duplicates" })),
    h("p.muted.small", { style: { margin: "12px 0" }, text: `${plural(open.length, "set")} of photos look the same. Compare them and leave out the extras.` }),
    h("button.btn.btn-small", { type: "button", onclick: () => openDuplicates(b) }, "Compare side by side"));
}

function shortClock(iso) { return clockOf(iso).replace(/:\d\d (am|pm)$/, " $1"); }

function renderRibbon(b, ribbon) {
  const p = b.preview;
  const track = h("div.ribbon-track");
  let info = "";
  if (p && !p.ok) {
    track.append(h("div.ribbon-warn", { text: p.error }));
  } else if (p) {
    p.warnings.forEach((w) => track.append(h("div.ribbon-warn", { text: w })));
    let day = null;
    p.order.forEach((item) => {
      const file = b.files[item.id];
      const group = b.groupOf(item.id);
      const date = item.when.slice(0, 10);
      if (date !== day && p.days.length > 1) track.append(h("span.ribbon-day", { text: niceDate(date) }));
      day = date;
      track.append(h("button.ribbon-item", {
        type: "button", style: { "--accent": ACCENTS[group?.color] || "#E8DDCB" },
        title: `${file.name}\nNew time: ${clockOf(item.when)}\nOld date from: ${file.date_source.replaceAll("-", " ")}`,
        onclick: () => group && openDrawer(b, group.id, item.id),
      }, thumbImg(file), shortClock(item.when)));
    });
    info = `${plural(p.photos, "photo")}, ${plural(p.videos, "video")} · ${p.days.length > 1 ? plural(p.days.length, "day") : niceDate(p.days[0].date)}`;
  }
  ribbon.replaceChildren(
    h("div.ribbon-head", {}, h("strong", { text: "Final order" }), h("span.small.muted", { text: info }),
      h("span.spacer"), h("span.small.muted", { text: "Click a photo to find it on the board" })),
    track);
}

export async function renderBoard(app, eventId) {
  const event = await api.get(`/api/events/${eventId}`);
  if (event.status === "stamped") { location.hash = `#/sorter/done/${eventId}`; return; }
  if (event.status !== "review") { location.hash = "#/sorter/new"; return; }
  const b = createBoard(event);
  const status = h("span.save-state", { "aria-live": "polite", text: "Saved" });
  const grid = h("div.groups");
  const ribbon = h("section.ribbon", { "aria-label": "Final order" });
  const undo = h("button.btn.btn-small", { type: "button", onclick: () => b.undo(), title: "Ctrl+Z" }, "↶ Undo");
  const redo = h("button.btn.btn-small", { type: "button", onclick: () => b.redo(), title: "Ctrl+Y" }, "↷ Redo");
  let sync = null;
  const saver = makeSaver(b, status, () => sync.clash());

  b.render = () => {
    grid.replaceChildren(...[duplicatesCard(b), ...b.groups.map((g, i) => groupCard(b, g, i))].filter(Boolean));
    undo.disabled = !b.history.length;
    redo.disabled = !b.future.length;
    refreshDrawer(b);
  };
  b.renderRibbon = () => renderRibbon(b, ribbon);
  b.changed = () => { b.render(); saver.soon(); };

  const keys = (e) => {
    if (e.target instanceof Element && e.target.matches("input, select, textarea")) return;
    const mod = e.ctrlKey || e.metaKey;
    const key = e.key.toLowerCase();
    if (mod && key === "z" && !e.shiftKey) { e.preventDefault(); b.undo(); }
    if (mod && (key === "y" || (key === "z" && e.shiftKey))) { e.preventDefault(); b.redo(); }
  };
  document.addEventListener("keydown", keys);
  app.cleanup = () => { sync.stop(); document.removeEventListener("keydown", keys); ribbon.remove(); closeDrawer(); saver.now(); };

  const weakCount = event.files.filter((f) => f.weak).length;
  mount(
    h("div.board-head", {},
      h("div", {}, title("h1", "", event.name, ""),
        h("p.muted", { style: { margin: 0 }, text: isTouchScreen()
          ? "Give each group its time slot, open a group to move photos, then continue."
          : "Give each group its time slot, drag photos between groups, then continue." })),
      h("span.spacer"), status,
      h("button.btn.btn-primary", { type: "button", onclick: async () => {
        await saver.now();
        location.hash = `#/sorter/preview/${eventId}`;
      } }, "Continue →")),
    h("div.toolbar", {},
      undo, redo,
      h("button.btn.btn-small", { type: "button", onclick: () => b.newGroup() }, "+ New group"),
      h("button.btn.btn-small", { type: "button", title: "Spread each day's window over the groups, in card order",
        onclick: () => { b.commit(fitTimes(b.groups, b.leftOut)); toast("Time slots lined up in card order."); } }, "Fit times to card order"),
      h("span.spacer"),
      h("span.small.muted", { text: `${event.ai ? "Grouped by the AI model" : "Grouped by colour and shape"} · ${plural(event.files.length, "file")}` }),
      weakCount ? h("span.chip.butter.small", { title: "Yellow dot on a photo = its old date came from the file name or file time" }, `● ${weakCount} unsure dates`) : null),
    grid,
  );
  document.body.append(ribbon);
  b.render();
  grid.querySelectorAll(".group").forEach((card, i) => {
    card.classList.add("fly-in");
    card.style.animationDelay = `${Math.min(i, 12) * 40}ms`;
  });
  sync = watchBoard(b, saver);
  saver.first();
}
