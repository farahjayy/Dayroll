// Keeps an open board in step with edits made on another device (laptop <-> phone).
// It asks the server for the event's revision every few seconds and loads the new board when it moved,
// but never while this device has unsaved changes or the user is typing in a field.
import { api, toast } from "./lib.js";

const POLL_MS = 2500;
const NOTE_OTHER_DEVICE = "Updated from your other device.";
const NOTE_CLASH = "This was also changed on your other device, so Dayroll loaded that version. Your last change wasn't kept.";

function isTyping() {
  const el = document.activeElement;
  return el instanceof Element && el.matches("input, textarea, select");
}

export function watchBoard(b, saver) {
  const id = b.event.id;
  let busy = false;
  let stopped = false;

  async function pull(note) {
    const fresh = await api.get(`/api/events/${id}`);
    if (fresh.status !== "review") { location.hash = fresh.status === "stamped" ? `#/sorter/done/${id}` : "#/sorter/new"; return; }
    b.adopt(fresh);
    b.render();
    b.preview = await api.post(`/api/events/${id}/preview`);
    b.renderRibbon();
    toast(note);
  }

  async function check() {
    if (busy || stopped || document.hidden || !saver.idle() || isTyping()) return;
    busy = true;
    try {
      const { revision, status } = await api.get(`/api/events/${id}/revision`);
      if (status !== "review") await pull(NOTE_OTHER_DEVICE);
      else if (revision !== b.revision && saver.idle()) await pull(NOTE_OTHER_DEVICE);
    } catch {
      /* a phone that slept or left Wi-Fi: try again at the next tick */
    } finally {
      busy = false;
    }
  }

  const timer = setInterval(check, POLL_MS);
  document.addEventListener("visibilitychange", check);
  return {
    stop: () => { stopped = true; clearInterval(timer); document.removeEventListener("visibilitychange", check); },
    clash: () => pull(NOTE_CLASH).catch(() => {}),
  };
}
