// New event: 1 choose folder → 2 how to sort (picker card) → 3 name, date, time window, timezone.
import {
  api, confirmDialog, device, formatBytes, h, icon, mount, plural, showError, title, toast, waitForJob,
} from "./lib.js";

const TIMEZONES = [
  ["Asia/Kuala_Lumpur", "Kuala Lumpur (+08:00)"], ["Asia/Singapore", "Singapore (+08:00)"],
  ["Asia/Jakarta", "Jakarta (+07:00)"], ["Asia/Bangkok", "Bangkok (+07:00)"], ["Asia/Tokyo", "Tokyo (+09:00)"],
  ["Asia/Seoul", "Seoul (+09:00)"], ["Asia/Dubai", "Dubai (+04:00)"], ["Australia/Sydney", "Sydney"],
  ["Europe/London", "London"], ["Europe/Paris", "Paris"], ["America/New_York", "New York"],
  ["America/Los_Angeles", "Los Angeles"],
];
const METHODS = [
  { id: "similarity", icon: "similar", name: "Look-alike moments", badge: "Recommended",
    text: "Photos taken at the same place and moment go together. Best for fixing WhatsApp dates." },
  { id: "label", icon: "label", name: "What's in them", badge: "Needs the AI model",
    text: "Food, selfies, scenery, group photos… one group per kind of picture." },
  { id: "date", icon: "calendar", name: "Existing dates", badge: "Fastest",
    text: "Use the times already in the files, split where there's a long gap." },
];

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function step(number, heading, body) {
  return h("div.step.locked", {}, h("span.step-num", { text: number }), h("div", {}, h("h3", { text: heading }), body));
}

export function renderNewEvent(app) {
  const state = { folder: null, summary: null, method: "similarity", recursive: false, downloading: false };
  const modelReady = () => Boolean(app.status?.model?.installed);
  const modelSize = () => formatBytes(app.status?.model?.bytes || 0);

  // ---- step 3 inputs are created first so step 1 can prefill them
  const name = h("input", { type: "text", maxLength: 80, placeholder: "e.g. Cafe hangout" });
  const day = h("input", { type: "date", value: todayIso() });
  const start = h("input", { type: "time", value: "10:00" });
  const end = h("input", { type: "time", value: "18:00" });
  const zone = h("select", {}, TIMEZONES.map(([value, label]) => h("option", { value, text: label })));
  zone.value = app.status?.timezone || "Asia/Kuala_Lumpur";

  // ---- step 1: folder
  const strip = h("div.summary-strip");
  const pathInput = h("input", { type: "text", placeholder: "…or paste a folder path", style: { flex: "1", minWidth: "min(300px, 100%)" } });
  const recursive = h("input", { type: "checkbox", onchange: () => {
    state.recursive = recursive.checked;
    if (state.folder) useFolder(state.folder);
  } });

  async function useFolder(path) {
    try {
      const summary = await api.post("/api/folder-summary", { path, recursive: state.recursive });
      Object.assign(state, { folder: summary.path, summary });
      strip.replaceChildren(
        h("span.path", { text: summary.path }),
        h("span.chip.coral", { text: plural(summary.photos, "photo") }),
        h("span.chip.sky", { text: plural(summary.videos, "video") }));
      if (!summary.photos && !summary.videos) {
        strip.append(h("span.chip.butter", { text: "No photos here. Try another folder or include sub-folders." }));
      }
      if (!name.value) name.value = summary.name;
      if (summary.suggested_date) day.value = summary.suggested_date;
      refresh();
    } catch (err) { showError(err); }
  }

  async function pick() {
    try {
      const { path } = await api.post("/api/pick-folder");
      if (path) useFolder(path);
    } catch (err) { showError(err); }
  }

  const s1 = step("1", "Choose the event's folder", [
    h("p.muted", { text: "Put every photo and video from the event in one folder first." }),
    h("div.row", {},
      device.remote ? null : h("button.btn.btn-primary", { type: "button", onclick: pick }, icon("folder", 20, "#FFFDF8"), "Choose folder…"),
      pathInput,
      h("button.btn.btn-ghost", { type: "button", onclick: () => pathInput.value.trim() && useFolder(pathInput.value.trim()) }, "Use")),
    h("div.row", { style: { marginTop: "10px" } }, h("label.check", {}, recursive, "Include sub-folders")),
    strip,
  ]);
  s1.classList.remove("locked");

  // ---- step 2: how to sort
  const methodButtons = METHODS.map((m) => h("button.method", {
    type: "button", role: "radio",
    onclick: () => {
      if (m.id === "label" && !modelReady()) { askDownload(); return; }
      state.method = m.id;
      refresh();
    },
  }, icon(m.icon, 28), h("strong", { text: m.name }), h("span.badge", { text: m.badge }), h("p.small.muted", { text: m.text })));
  const aiNote = h("div.ai-note");

  async function askDownload() {
    const bytes = app.status?.model?.bytes || 0;
    const yes = await confirmDialog("Download the AI model?", [
      `This is a one-time download of ${modelSize()} (exactly ${bytes.toLocaleString()} bytes).`,
      "After that, Dayroll looks at your photos entirely on this laptop. Nothing is uploaded.",
    ], `Download ${modelSize()}`, "Not now");
    if (!yes) return;
    state.downloading = true;
    const label = h("span", { text: "Downloading the AI model… 0%" });
    aiNote.replaceChildren(label);
    try {
      const { job } = await api.post("/api/model/download");
      await waitForJob(job, (j) => {
        label.textContent = `Downloading the AI model… ${j.total ? Math.floor((100 * j.done) / j.total) : 0}%`;
      });
      app.status = await api.get("/api/status");
      toast("The AI model is ready. Everything now runs offline.");
    } catch (err) { showError(err); }
    state.downloading = false;
    refresh();
  }

  const s2 = step("2", "How should Dayroll sort them?", [
    h("div.methods", { role: "radiogroup", "aria-label": "Sort method" }, methodButtons), aiNote,
  ]);

  // ---- step 3: details
  const go = h("button.btn.btn-primary", { type: "button", onclick: submit }, "Sort my photos");
  const s3 = step("3", "When did it happen?", [
    h("p.muted", { text: "Roughly is fine. On the next screen you'll give each group its own time slot, and you can set a different day per group for trips." }),
    h("div.when-grid", {},
      h("div.field", {}, h("label", { text: "Event name" }), name),
      h("div.field", {}, h("label", { text: "Date" }), day),
      h("div.field", {}, h("label", { text: "Started" }), start),
      h("div.field", {}, h("label", { text: "Ended" }), end)),
    h("div.row", { style: { marginTop: "14px", alignItems: "flex-end" } },
      h("div.field", {}, h("label", { text: "Timezone" }), zone), h("span.spacer"), go),
  ]);

  async function submit() {
    go.disabled = true;
    try {
      const body = { folder: state.folder, name: name.value, sort_method: state.method, date: day.value,
                     start: start.value, end: end.value, timezone: zone.value, recursive: state.recursive };
      const { event, job } = await api.post("/api/events", body);
      location.hash = `#/sorter/scan/${event}/${job}`;
    } catch (err) {
      showError(err);
      go.disabled = false;
    }
  }

  function refresh() {
    const hasFiles = Boolean(state.summary && state.summary.photos + state.summary.videos > 0);
    s1.classList.toggle("done", hasFiles);
    s2.classList.toggle("locked", !hasFiles);
    s2.classList.toggle("done", hasFiles);
    s3.classList.toggle("locked", !hasFiles);
    methodButtons.forEach((b, i) => {
      b.setAttribute("aria-checked", String(METHODS[i].id === state.method));
      b.setAttribute("aria-disabled", String(METHODS[i].id === "label" && !modelReady()));
    });
    if (!state.downloading) {
      aiNote.replaceChildren(modelReady()
        ? h("span", { text: "✓ The AI model is installed. Look-alike moments and content labels use it, offline." })
        : h("span", {}, "Without the AI model, look-alike sorting uses a simpler colour-and-shape match. ",
            h("button.btn.btn-small", { type: "button", onclick: askDownload }, `Get the AI model (${modelSize()})`)));
    }
    go.disabled = !hasFiles || (state.method === "label" && !modelReady());
  }

  mount(h("div.steps", {},
    title("h1", "A new ", "event", ""),
    h("p.muted", { text: "Three quick steps, then Dayroll does the sorting." }),
    h("div.card", {}, s1, s2, s3)));
  refresh();
}
