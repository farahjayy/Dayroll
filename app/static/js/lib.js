// Shared helpers: API calls, job polling, a tiny safe DOM builder, icons, toasts, dialogs.
// Never uses innerHTML with data: every text goes through textContent.

const CHANGE_HEADER = { "X-Dayroll": "1", "Content-Type": "application/json" };
const POLL_MS = 350;

// True when this page is open on a phone (not on the laptop itself): no folder dialog there.
export const device = { remote: false };

export class ApiError extends Error {
  constructor(message, status = 0) { super(message); this.status = status; }
}

async function request(method, url, body) {
  const options = { method, headers: method === "GET" ? {} : CHANGE_HEADER };
  if (body !== undefined) options.body = JSON.stringify(body);
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new ApiError("Dayroll isn't answering. Is its window still open?");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again.";
    throw new ApiError(detail, response.status);
  }
  return data;
}

export const api = {
  get: (url) => request("GET", url),
  post: (url, body = {}) => request("POST", url, body),
  put: (url, body) => request("PUT", url, body),
  delete: (url) => request("DELETE", url),
};

export async function waitForJob(jobId, onProgress = () => {}) {
  for (;;) {
    const job = await api.get(`/api/jobs/${jobId}`);
    onProgress(job);
    if (job.finished) {
      if (job.error) throw new ApiError(job.error);
      return job.result;
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
}

// h("div.card#id", {onclick, attrs...}, children...) -> Element
export function h(spec, props = {}, ...children) {
  const [tagAndId, ...classes] = spec.split(".");
  const [tag, id] = tagAndId.split("#");
  const el = document.createElement(tag || "div");
  if (id) el.id = id;
  if (classes.length) el.className = classes.join(" ");
  for (const [key, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2), value);
    else if (key === "class") el.className = [el.className, value].filter(Boolean).join(" ");
    else if (key === "text") el.textContent = value;
    else if (key === "style" && typeof value === "object") Object.assign(el.style, value);
    else if (key === "value") el.value = value;
    else if (typeof value === "boolean" || typeof value === "number") {
      if (key in el) el[key] = value; else el.setAttribute(key, String(value));
    } else el.setAttribute(key, value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

// Headline with one italic accent word: title("h1", "Your day, back in ", "order", ".")
export function title(tag, before, accent, after = "") {
  return h(tag, {}, before, h("em", { text: accent }), after);
}

export function mount(...nodes) {
  const app = document.getElementById("app");
  app.replaceChildren(...nodes.flat(Infinity).filter((n) => n !== null && n !== undefined && n !== false));
  app.focus({ preventScroll: true });
  window.scrollTo(0, 0);
  return app;
}

export function toast(message, kind = "info", ms = 3200) {
  const box = h("div.toast", { class: kind === "error" ? "error" : "" }, message);
  document.getElementById("toasts").append(box);
  setTimeout(() => box.remove(), ms);
}

export function showError(err) {
  toast(err instanceof Error ? err.message : String(err), "error", 6500);
}

export function dialog(content, { wide = false, onClose } = {}) {
  const box = h("dialog", { class: wide ? "wide" : "" }, content);
  box.addEventListener("close", () => { box.remove(); onClose?.(); });
  box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
  document.body.append(box);
  box.showModal();
  return box;
}

export function confirmDialog(heading, message, yes = "Yes", no = "Cancel") {
  return new Promise((resolve) => {
    let answer = false;
    const box = dialog([
      h("h2", { text: heading }),
      ...[].concat(message).map((line) => h("p.muted", { text: line })),
      h("div.actions", {},
        h("button.btn.btn-ghost", { type: "button", onclick: () => box.close() }, no),
        h("button.btn.btn-primary", { type: "button", onclick: () => { answer = true; box.close(); } }, yes)),
    ], { onClose: () => resolve(answer) });
  });
}

let openMenu = null;
export function popupMenu(anchor, items) {
  closeMenu();
  const menu = h("div.menu", { role: "menu" }, items.map((item) => {
    if (item === "-") return h("hr");
    if (item instanceof Node) return item;
    return h("button", { type: "button", role: "menuitem", onclick: () => { closeMenu(); item.run(); } }, item.label);
  }));
  document.body.append(menu);
  const rect = anchor.getBoundingClientRect();
  const left = Math.min(rect.left, window.innerWidth - menu.offsetWidth - 12);
  const below = rect.bottom + menu.offsetHeight + 8 <= window.innerHeight;
  Object.assign(menu.style, {
    left: `${Math.max(12, left)}px`,
    top: `${Math.max(12, below ? rect.bottom + 6 : rect.top - menu.offsetHeight - 6)}px`,
  });
  menu.querySelector("button")?.focus();
  openMenu = menu;
  setTimeout(() => document.addEventListener("pointerdown", outside), 0);
  menu.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeMenu(); anchor.focus(); } });
  return menu;
}
function outside(e) { if (openMenu && !openMenu.contains(e.target)) closeMenu(); }
export function closeMenu() {
  openMenu?.remove();
  openMenu = null;
  document.removeEventListener("pointerdown", outside);
}

export function formatBytes(bytes) {
  return bytes > 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.round(bytes / 1e6)} MB`;
}

export function plural(n, word, many = `${word}s`) {
  return `${n} ${n === 1 ? word : many}`;
}

// Times arrive as ISO strings with the event's offset; show them as written (no browser timezone shift).
export function clockOf(iso) {
  const [hh, mm, ss] = iso.slice(11, 19).split(":").map(Number);
  const suffix = hh < 12 ? "am" : "pm";
  return `${hh % 12 || 12}:${String(mm).padStart(2, "0")}:${String(ss).padStart(2, "0")} ${suffix}`;
}

export function niceDate(isoDate) {
  const [y, m, d] = isoDate.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString([], { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}

export function thumbUrl(sha1) { return `/thumbs/${sha1}.jpg`; }

export const prefersReducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
// Touch screens can't hover, drag-and-drop or double-click, so help text has to say "tap" instead.
export const isTouchScreen = () => window.matchMedia("(hover: none)").matches;

// --- icons (original, simple rounded line drawings)
const ICONS = {
  food: "M5 11h14a7 7 0 0 1-14 0Zm2-4c0-2 2-2 2-4m3 4c0-2 2-2 2-4m3 4c0-2 2-2 2-4",
  selfie: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 9a7 7 0 0 1 14 0",
  group: "M8 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM2 20a6 6 0 0 1 12 0m-2 0a6 6 0 0 1 10 0",
  cafe: "M4 9h12v5a5 5 0 0 1-10 0V9Zm12 1h2a2 2 0 0 1 0 4h-2M7 3v3m3-3v3m3-3v3",
  scenery: "M3 19l6-8 4 5 3-3 5 6H3Zm13-11a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
  street: "M4 21V8l5-3v16m0-9h6v9m0-6h5v6M3 21h18",
  pet: "M7 10a2 2 0 1 0 0-4 2 2 0 0 0 0 4Zm10 0a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM4 14a2 2 0 1 0 0-4m16 4a2 2 0 1 0 0-4M8 19c0-3 2-5 4-5s4 2 4 5c0 1-1 2-4 2s-4-1-4-2Z",
  night: "M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10Z",
  screen: "M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Zm3 15h4",
  text: "M6 3h9l4 4v14H6V3Zm3 7h7m-7 4h7m-7 4h4",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-13v4l3 2",
  question: "M9 9a3 3 0 1 1 4 2.8c-.7.3-1 .9-1 1.7V14m0 4h.01",
  spark: "M12 3v4m0 10v4M3 12h4m10 0h4M6 6l2.5 2.5m7 7L18 18M6 18l2.5-2.5m7-7L18 6",
  copies: "M8 8h10v12H8zM6 16H4V4h12v2",
  folder: "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z",
  similar: "M4 6h7v7H4zM13 11h7v7h-7zM8 13v4h5",
  label: "M3 12V4h8l10 10-8 8L3 12Zm5-5h.01",
  calendar: "M4 6h16v14H4zM4 10h16M8 3v4m8-4v4",
  check: "M5 12l5 5L20 7",
};
export function icon(name, size = 22, stroke = "#2B2623") {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", size);
  svg.setAttribute("height", size);
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", ICONS[name] || ICONS.spark);
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", stroke);
  path.setAttribute("stroke-width", "1.8");
  path.setAttribute("stroke-linecap", "round");
  path.setAttribute("stroke-linejoin", "round");
  svg.append(path);
  return svg;
}

export const ACCENTS = { coral: "#F2735B", sage: "#8FB996", butter: "#F4C95D", sky: "#8EC5E8", lilac: "#B9A3E3", peach: "#F6B58A" };
