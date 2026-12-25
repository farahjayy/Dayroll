// Scanning: stat tiles, a swirling collage with a progress ring, cycling microcopy.
import { ACCENTS, api, h, mount, prefersReducedMotion, showError, title, waitForJob } from "./lib.js";

const LINES = ["Unpacking the camera roll…", "Squinting at timestamps…", "Sniffing out the duplicates…",
  "Matching look-alike moments…", "Lining everything up…"];
const RING = 2 * Math.PI * 160;
const LINGER_MS = 1400;

function stat(label) {
  const value = h("b", { text: "–" });
  return { el: h("div.stat", {}, value, h("span", { text: label })), set: (v) => { value.textContent = v; } };
}

function swirl() {
  const colors = Object.values(ACCENTS);
  const tiles = Array.from({ length: 14 }, (_, i) => {
    const angle = (i / 14) * 2 * Math.PI;
    const radius = 95 + (i % 3) * 18;
    return h("i", { style: {
      transform: `translate(${Math.cos(angle) * radius}px, ${Math.sin(angle) * radius}px) rotate(${((i * 37) % 30) - 15}deg)`,
      background: `linear-gradient(150deg, ${colors[i % colors.length]}, #fff 160%)`,
    } });
  });
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 340 340");
  svg.classList.add("ring");
  for (const cls of ["ring-track", "ring-fill"]) {
    const c = document.createElementNS(ns, "circle");
    Object.entries({ cx: 170, cy: 170, r: 160, fill: "none", "stroke-width": 8, "stroke-linecap": "round", class: cls })
      .forEach(([k, v]) => c.setAttribute(k, v));
    svg.append(c);
  }
  const fill = svg.querySelector(".ring-fill");
  fill.setAttribute("stroke-dasharray", RING);
  fill.setAttribute("stroke-dashoffset", RING);
  const pct = h("b", { text: "0%" });
  const el = h("div.swirl", {}, svg, h("div.swirl-tiles", { "aria-hidden": "true" }, tiles),
    h("div.swirl-center", {}, h("div", {}, pct, h("span.small.muted", { text: "of this step" }))));
  return { el, set: (fraction) => {
    fill.setAttribute("stroke-dashoffset", RING * (1 - fraction));
    pct.textContent = `${Math.round(fraction * 100)}%`;
  } };
}

export async function renderScan(app, eventId, jobId) {
  const stats = ["Total files", "Photos", "Videos", "Groups found", "Duplicates", "Time left"].map(stat);
  const ring = swirl();
  const phase = h("p.phase", { "aria-live": "polite", text: LINES[0] });
  const skip = h("a.btn.btn-ghost.hidden", { href: `#/sorter/board/${eventId}` }, "Open the board now");
  mount(
    title("h1", "Sorting your ", "photos", "…"),
    h("div.stats", {}, stats.map((s) => s.el)),
    h("div.swirl-wrap", {}, ring.el), phase, h("div.actions", { style: { justifyContent: "center" } }, skip),
  );
  let line = 0;
  const cycle = setInterval(() => { line = (line + 1) % LINES.length; }, 4000);
  app.cleanup = () => clearInterval(cycle);
  const phaseStart = { name: "", at: Date.now() };
  try {
    await waitForJob(jobId, (job) => {
      if (job.phase !== phaseStart.name) Object.assign(phaseStart, { name: job.phase, at: Date.now() });
      const fraction = job.total ? job.done / job.total : 0;
      ring.set(Math.min(1, fraction));
      phase.textContent = job.phase && job.phase !== "Starting" ? `${job.phase}…` : LINES[line];
      if (job.phase === "Reading your files" && job.total) stats[0].set(job.total);
      const elapsed = (Date.now() - phaseStart.at) / 1000;
      const left = fraction > 0.05 ? Math.max(0, Math.round(elapsed / fraction - elapsed)) : null;
      stats[5].set(left === null ? "…" : left < 60 ? `${left}s` : `${Math.ceil(left / 60)} min`);
    });
  } catch (err) {
    clearInterval(cycle);
    mount(h("div.card", {}, h("h2", { text: "Couldn't sort this folder" }), h("p.error", { text: err.message }),
      h("a.btn.btn-primary", { href: "#/sorter/new" }, "Try again")));
    return;
  }
  clearInterval(cycle);
  try {
    const event = await api.get(`/api/events/${eventId}`);
    const photos = event.files.filter((f) => f.kind === "photo").length;
    [event.files.length, photos, event.files.length - photos, event.groups.length,
      event.duplicates.length, "0s"].forEach((v, i) => stats[i].set(v));
    ring.set(1);
    phase.textContent = `Found ${event.groups.length} groups. Opening your board…`;
    skip.classList.remove("hidden");
    setTimeout(() => {
      if (location.hash.startsWith(`#/sorter/scan/${eventId}`)) location.hash = `#/sorter/board/${eventId}`;
    }, prefersReducedMotion() ? 300 : LINGER_MS);
  } catch (err) { showError(err); }
}
