// Router: #/ home · #/sorter/... Event Sorter · #/sweep PhotoSweep.
import { api, closeMenu, device, h, mount, showError } from "./lib.js";
import { renderHome } from "./home.js";
import { renderNewEvent } from "./sorter-new.js";
import { renderScan } from "./sorter-scan.js";
import { renderBoard } from "./sorter-board.js";
import { renderPreview, renderDone } from "./sorter-finish.js";
import { renderSweep } from "./sweep.js";

const SPLASH_MIN_MS = 900;
export const app = { status: null, cleanup: null };

const routes = [
  [/^#?\/?$/, () => renderHome(app)],
  [/^#\/sorter\/new$/, () => renderNewEvent(app)],
  [/^#\/sorter\/scan\/([a-z0-9-]+)\/([0-9a-f]+)$/, (m) => renderScan(app, m[1], m[2])],
  [/^#\/sorter\/board\/([a-z0-9-]+)$/, (m) => renderBoard(app, m[1])],
  [/^#\/sorter\/preview\/([a-z0-9-]+)$/, (m) => renderPreview(app, m[1])],
  [/^#\/sorter\/done\/([a-z0-9-]+)$/, (m) => renderDone(app, m[1])],
  [/^#\/sweep(?:\/(sort|dedupe))?$/, (m) => renderSweep(app, m[1] || "sort")],
];

async function route() {
  app.cleanup?.();
  app.cleanup = null;
  // Dialogs, menus and the board ribbon live outside #app, so a new page must close them itself.
  closeMenu();
  document.querySelectorAll("dialog[open]").forEach((d) => d.close());
  const hash = location.hash || "#/";
  document.querySelectorAll("[data-nav]").forEach((a) => {
    a.classList.toggle("active", hash.startsWith(`#/${a.dataset.nav}`));
  });
  for (const [pattern, render] of routes) {
    const match = hash.match(pattern);
    if (match) {
      try {
        await render(match);
      } catch (err) {
        showError(err);
      }
      return;
    }
  }
  mount(h("div.card", {}, h("h2", { text: "Hmm, that page doesn't exist." }), h("a.btn", { href: "#/" }, "Go home")));
}

async function start() {
  const [status] = await Promise.all([
    api.get("/api/status").catch((err) => { showError(err); return null; }),
    new Promise((resolve) => setTimeout(resolve, SPLASH_MIN_MS)),
  ]);
  app.status = status;
  device.remote = Boolean(status?.remote);
  window.addEventListener("hashchange", route);
  route();
}

start();
