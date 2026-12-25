// Board extras: the open-group drawer, the duplicates compare dialog, and the zoom view.
import { dialog, h, isTouchScreen, plural, popupMenu, thumbUrl, toast } from "./lib.js";

let drawer = null; // { groupId, selection:Set, panel, onKey }

function fileUrl(b, id) { return `/api/events/${b.event.id}/files/${id}`; }

export function zoom(b, fileId) {
  const file = b.files[fileId];
  const media = file.kind === "video"
    ? h("video", { src: fileUrl(b, fileId), controls: true })
    : h("img", { src: fileUrl(b, fileId), alt: file.name });
  dialog([h("div.zoom", {}, media),
    h("p.small.muted", { style: { marginTop: "10px" }, text: `${file.name} · old date from ${file.date_source.replaceAll("-", " ")}` })],
  { wide: true });
}

function moveToMenu(b, ids, anchor, exceptId) {
  popupMenu(anchor, [
    ...b.groups.filter((g) => g.id !== exceptId).map((g) => ({ label: `→ ${g.name}`, run: () => {
      drawer?.selection.clear();
      b.moveFiles(ids, g.id);
      toast(`Moved ${plural(ids.length, "photo")} to ${g.name}.`);
    } })),
    { label: "→ A new group", run: () => { drawer?.selection.clear(); b.newGroup(ids); } },
  ]);
}

function fileMenu(b, id, group, anchor) {
  const index = group.file_ids.indexOf(id);
  const out = b.leftOut.has(id);
  popupMenu(anchor, [
    { label: "Zoom", run: () => zoom(b, id) },
    { label: "Move earlier", run: () => index > 0 && b.moveFiles([id], group.id, group.file_ids[index - 1]) },
    { label: "Move later", run: () => index < group.file_ids.length - 1 && b.moveFiles([id], group.id, group.file_ids[index + 2] ?? null) },
    { label: "Move to another group…", run: () => moveToMenu(b, [id], anchor, group.id) },
    { label: out ? "Bring back" : "Leave out (don't copy)", run: () => b.setLeftOut([id], !out) },
  ]);
}

function thumbTile(b, id, group) {
  const file = b.files[id];
  const selected = drawer.selection.has(id);
  const out = b.leftOut.has(id);
  const tile = h("div.thumb", {
    class: [selected ? "selected" : "", out ? "left-out" : ""].filter(Boolean).join(" "),
    draggable: "true", tabindex: "0", role: "button", "aria-pressed": String(selected),
    "aria-label": `${file.name}${out ? ", left out" : ""}${file.weak ? ", unsure date" : ""}`, "data-id": id,
  },
  file.thumb ? h("img", { src: thumbUrl(file.sha1), alt: file.name, loading: "lazy" }) : h("span.ph", { text: file.name }),
  file.weak ? h("span.weak", { title: "Unsure date (file name or file time only)" }) : null,
  file.kind === "video" ? h("span.vid", { text: "video" }) : null);
  const more = h("button.more", { type: "button", "aria-label": `Options for ${file.name}`, text: "⋯" });
  tile.append(more);
  const toggle = () => {
    if (drawer.selection.has(id)) drawer.selection.delete(id); else drawer.selection.add(id);
    refreshDrawer(b);
    drawer.panel.querySelector(`[data-id="${id}"]`)?.focus();
  };
  tile.addEventListener("click", (e) => { if (!more.contains(e.target)) toggle(); });
  tile.addEventListener("dblclick", () => zoom(b, id));
  tile.addEventListener("keydown", (e) => {
    if (e.target !== tile) return;
    if (e.key === " " || e.key === "Enter") { e.preventDefault(); toggle(); }
  });
  more.addEventListener("click", () => fileMenu(b, id, group, more));
  tile.addEventListener("dragstart", (e) => {
    const ids = drawer.selection.has(id) ? group.file_ids.filter((x) => drawer.selection.has(x)) : [id];
    e.dataTransfer.setData("dayroll/files", JSON.stringify(ids));
    e.dataTransfer.effectAllowed = "move";
  });
  tile.addEventListener("dragover", (e) => {
    if (e.dataTransfer.types.includes("dayroll/files")) { e.preventDefault(); tile.classList.add("drag-over"); }
  });
  tile.addEventListener("dragleave", () => tile.classList.remove("drag-over"));
  tile.addEventListener("drop", (e) => {
    e.preventDefault();
    e.stopPropagation();
    tile.classList.remove("drag-over");
    b.moveFiles(JSON.parse(e.dataTransfer.getData("dayroll/files")), group.id, id);
  });
  return tile;
}

// Outline the board card of the open group, so it stands out while the board stays usable beside the drawer.
function markOpenCard() {
  document.querySelectorAll(".group[data-group]").forEach((card) => {
    card.classList.toggle("is-open", card.dataset.group === drawer?.groupId);
  });
}

// The drawer is a side panel, not a modal: the board moves left and stays scrollable,
// so photos can be dragged straight onto any group card.
export function openDrawer(b, groupId, focusId = null) {
  closeDrawer();
  const panel = h("aside.drawer", { "aria-label": "Group photos" });
  const onKey = (e) => {
    if (e.key !== "Escape" || document.querySelector(".menu, dialog[open]")) return;
    if (e.target instanceof Element && e.target.matches("input, textarea, select")) return;
    closeDrawer();
  };
  drawer = { groupId, selection: new Set(focusId ? [focusId] : []), panel, onKey };
  document.body.append(panel);
  document.body.classList.add("drawer-open");
  document.addEventListener("keydown", onKey);
  refreshDrawer(b);
  const target = focusId && panel.querySelector(`[data-id="${focusId}"]`);
  (target || panel.querySelector("button")).focus();
  target?.scrollIntoView({ block: "center" });
}

export function closeDrawer() {
  if (!drawer) return;
  document.removeEventListener("keydown", drawer.onKey);
  drawer.panel.remove();
  drawer = null;
  document.body.classList.remove("drawer-open");
  markOpenCard();
}

export function refreshDrawer(b) {
  if (!drawer) return;
  const group = b.group(drawer.groupId);
  if (!group) { closeDrawer(); return; }
  [...drawer.selection].forEach((id) => { if (!group.file_ids.includes(id)) drawer.selection.delete(id); });
  const picked = group.file_ids.filter((id) => drawer.selection.has(id));
  const allOut = picked.length > 0 && picked.every((id) => b.leftOut.has(id));
  const scroll = drawer.panel.querySelector(".drawer-body")?.scrollTop || 0;
  drawer.panel.replaceChildren(
    h("div.drawer-head", {},
      h("div.row", {},
        h("h2", { style: { margin: 0 }, text: group.name }),
        h("span.chip", { text: plural(group.file_ids.length, "photo") }), h("span.spacer"),
        h("button.btn-icon", { type: "button", "aria-label": "Close", text: "✕", onclick: closeDrawer })),
      h("p.small.muted", { text: isTouchScreen()
        ? "Tap to select, then “Move selected to…” · ⋯ on a photo to zoom or reorder · yellow dot = unsure date"
        : "Click to select · drag to reorder, or onto any group card on the left (scroll the board to find it) · double-click to zoom · yellow dot = unsure date" }),
      h("div.row", {},
        h("span.small", { text: picked.length ? `${picked.length} selected` : "Nothing selected" }),
        h("button.btn.btn-small", { type: "button", disabled: !picked.length,
          onclick: (e) => moveToMenu(b, picked, e.currentTarget, group.id) }, "Move selected to…"),
        h("button.btn.btn-small", { type: "button", disabled: !picked.length,
          onclick: () => { drawer.selection.clear(); b.newGroup(picked); } }, "New group from selected"),
        h("button.btn.btn-small", { type: "button", disabled: !picked.length,
          onclick: () => b.setLeftOut(picked, !allOut) }, allOut ? "Bring back" : "Leave out"),
        h("button.btn.btn-small.btn-ghost", { type: "button", onclick: () => {
          const all = picked.length === group.file_ids.length;
          group.file_ids.forEach((id) => (all ? drawer.selection.delete(id) : drawer.selection.add(id)));
          refreshDrawer(b);
        } }, picked.length === group.file_ids.length && picked.length ? "Select none" : "Select all"))),
    h("div.drawer-body", {},
      group.file_ids.length ? h("div.grid", {}, group.file_ids.map((id) => thumbTile(b, id, group)))
        : h("p.muted", { text: "This group is empty. Drag photos onto its card, or remove it from the card's ⋯ menu." })));
  drawer.panel.querySelector(".drawer-body").scrollTop = scroll;
  markOpenCard();
}

export function openDuplicates(b) {
  let box = null;
  const content = h("div");
  const redraw = () => {
    const sets = b.event.duplicates.filter((set) => !b.reviewedDuplicates.has(set.join()));
    if (!sets.length) { box?.close(); toast("All duplicates reviewed."); return; }
    content.replaceChildren(
      h("h2", { text: "Possible duplicates" }),
      h("p.muted", { text: "Left-out photos aren't copied to the output and stay where they are. Nothing is deleted." }),
      ...sets.map((set) => h("section.dup-set", {},
        h("div.compare", {}, set.map((id, i) => {
          const f = b.files[id];
          return h("figure", {}, h("img", { src: thumbUrl(f.sha1), alt: f.name }),
            h("figcaption", {}, `${i === 0 ? "★ suggested keeper · " : ""}${f.name}${f.width ? ` · ${f.width}×${f.height}` : ""}`));
        })),
        h("div.row", {},
          h("button.btn.btn-small", { type: "button", onclick: () => {
            b.reviewedDuplicates.add(set.join());
            b.render();
            redraw();
          } }, set.length === 2 ? "Keep both" : "Keep all"),
          h("button.btn.btn-small", { type: "button", onclick: () => {
            b.reviewedDuplicates.add(set.join());
            b.setLeftOut(set.slice(1), true);
            redraw();
          } }, set.length > 2 ? "Leave the others out" : "Leave one out")))));
  };
  redraw();
  box = dialog(content, { wide: true });
}
