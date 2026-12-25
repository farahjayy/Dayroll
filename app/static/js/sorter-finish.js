// Stamp preview → writing progress → done.
import { ACCENTS, api, clockOf, h, mount, niceDate, plural, showError, title, waitForJob } from "./lib.js";

function tile(value, label) {
  return h("div.stat", {}, h("b", { text: String(value) }), h("span", { text: label }));
}

function phoneGuide() {
  return h("details.guide", {},
    h("summary", { text: "How to put them back on my phone" }),
    h("ol", {},
      h("li", { text: "Connect your phone to the laptop with a cable (Android: choose “File transfer”)." }),
      h("li", { text: "Copy the whole output folder into the phone's Pictures (Android), or import it with the Photos app / Finder (iPhone)." }),
      h("li", { text: "Delete the old copies of these photos from the phone's gallery so they don't show twice." }),
      h("li", { text: "If the gallery still shows old dates, restart the phone so it re-reads the files." }),
      h("li", { text: "Google Photos: upload the new files and delete the old ones there too, or you'll see both." })));
}

export async function renderPreview(app, eventId) {
  const event = await api.get(`/api/events/${eventId}`);
  if (event.status === "stamped") { location.hash = `#/sorter/done/${eventId}`; return; }
  const p = await api.post(`/api/events/${eventId}/preview`);
  const back = h("a.btn.btn-ghost", { href: `#/sorter/board/${eventId}` }, "← Back to the board");
  if (!p.ok) {
    mount(title("h1", "Almost ", "there", ""), h("div.card", {}, h("p.error", { text: p.error }), back));
    return;
  }
  const go = h("button.btn.btn-primary", { type: "button" }, "Stamp my photos");
  const progress = h("div.hidden", {}, h("div.progress", {}, h("i")), h("p.muted.small", { "aria-live": "polite" }));
  go.addEventListener("click", () => stamp(eventId, go, back, progress));
  mount(
    title("h1", "Ready to ", "stamp", "?"),
    h("div.card", {},
      h("div.summary", {},
        tile(p.photos, "Photos to write"), tile(p.videos, "Videos to write"),
        tile(p.left_out, "Left out"), tile(p.days.length, p.days.length === 1 ? "Day" : "Days")),
      h("table.days", {},
        h("thead", {}, h("tr", {}, h("th", { text: "Day" }), h("th", { text: "First" }), h("th", { text: "Last" }), h("th", { text: "Files" }))),
        h("tbody", {}, p.days.map((d) => h("tr", {},
          h("td", { text: niceDate(d.date) }), h("td", { text: clockOf(d.first) }),
          h("td", { text: clockOf(d.last) }), h("td", { text: String(d.count) }))))),
      h("p", { style: { marginTop: "16px" } }, h("strong", { text: "Timezone: " }), p.timezone),
      h("p", {}, h("strong", { text: "New folder: " }), h("span.path", { text: p.output })),
      h("p", {}, h("strong", { text: "New names look like:" })),
      h("ul.names", {}, p.examples.map((n) => h("li", { text: n }))),
      p.warnings.map((w) => h("div.warn", { text: w })),
      h("div.note", {},
        h("strong", { text: "What happens next: " }),
        "Dayroll copies each photo into the new folder with its new date and name, then reads every copy back to check it. ",
        "Only when everything checks out are your originals moved into an “originals-replaced” folder inside the event folder. ",
        "Nothing is deleted. Left-out photos stay where they are."),
      progress,
      h("div.actions", {}, back, go)));
}

async function stamp(eventId, go, back, progress) {
  go.disabled = true;
  back.classList.add("hidden");
  progress.classList.remove("hidden");
  const bar = progress.querySelector("i");
  const label = progress.querySelector("p");
  try {
    const { job } = await api.post(`/api/events/${eventId}/stamp`);
    await waitForJob(job, (j) => {
      bar.style.width = `${j.total ? Math.round((100 * j.done) / j.total) : 5}%`;
      label.textContent = `${j.phase}… ${j.total ? `${j.done} of ${j.total}` : ""}`;
    });
    location.hash = `#/sorter/done/${eventId}`;
  } catch (err) {
    showError(err);
    label.textContent = `Stopped: ${err.message}`;
    back.classList.remove("hidden");
    go.disabled = false;
  }
}

export async function renderDone(app, eventId) {
  const event = await api.get(`/api/events/${eventId}`);
  const r = event.result;
  if (!r) { location.hash = `#/sorter/board/${eventId}`; return; }
  const colors = Object.values(ACCENTS);
  const confetti = h("div.confetti", { "aria-hidden": "true" }, Array.from({ length: 18 }, (_, i) => h("i", { style: {
    left: `${10 + i * 4.6}%`, background: colors[i % colors.length], animationDelay: `${(i % 6) * 70}ms`,
  } })));
  mount(
    h("div.card", {},
      h("div.celebrate", {}, confetti, title("h1", "Your photos, back in ", "order", "."),
        h("p.muted", { text: `${event.name} is ready.` })),
      h("div.summary", {},
        tile(r.photos, "Photos written"), tile(r.videos, "Videos written"),
        tile(r.left_out, "Left out"), tile(r.file_time_only.length + r.warnings.length, "Warnings")),
      r.file_time_only.length ? h("div.warn", { text: `${plural(r.file_time_only.length, "file")} could only store the date in the file time: ${r.file_time_only.join(", ")}` }) : null,
      r.warnings.map((w) => h("div.warn", { text: w })),
      h("p", {}, h("strong", { text: "New folder: " }), h("span.path", { text: r.output })),
      r.staging ? h("p", {}, h("strong", { text: "Your originals are safe in: " }), h("span.path", { text: r.staging })) : null,
      h("p.muted", { text: "When you're happy with the new photos, delete the originals-replaced folder yourself. Dayroll never deletes anything." }),
      h("div.row", { style: { marginTop: "18px" } },
        h("button.btn.btn-primary", { type: "button", onclick: () => api.post(`/api/events/${eventId}/open`).catch(showError) }, "Open output folder"),
        h("a.btn", { href: "#/sorter/new" }, "Start another event"),
        h("a.btn.btn-ghost", { href: "#/" }, "Home")),
      phoneGuide()));
}
