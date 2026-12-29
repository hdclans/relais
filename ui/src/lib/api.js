// Thin client for the TeamPaste HTTP API (listed in teampaste/handler.py).

import { t } from "./i18n.js";

const RETRIES = 5;

// POST and return the reply text. A 429 (the server's rate limit) is waited out and
// retried, so a long batch of uploads slows down instead of failing.
async function post(url, body) {
  for (let attempt = 1; ; attempt++) {
    let res;
    try {
      res = await fetch(url, { method: "POST", body });
    } catch {
      throw new Error(t("unreachable"));
    }
    const text = (await res.text()).trim();
    if (res.status === 429 && attempt < RETRIES) {
      const seconds = Math.min(Number(res.headers.get("Retry-After")) || 2, 30);
      await new Promise(resolve => setTimeout(resolve, seconds * 1000));
      continue;
    }
    if (!res.ok) throw new Error(text || t("error", { status: res.status }));
    return text;
  }
}

// Live state pushed by the server. onStatus receives "online", "offline" (retrying)
// or "closed" (refused, e.g. the browser check expired). When the server has too many live
// pages, it sends the state as a "once" event and closes: the page reconnects later, still online.
export function subscribe(onState, onStatus) {
  const source = new EventSource("/events");
  let once = false;
  const receive = e => {
    onStatus("online");
    onState(JSON.parse(e.data));
  };
  source.onopen = () => onStatus("online");
  source.onmessage = e => { once = false; receive(e); };
  source.addEventListener("once", e => { once = true; receive(e); });
  source.onerror = () => {
    if (source.readyState === EventSource.CLOSED) onStatus("closed");
    else if (once) once = false;  // expected end of a one-off stream
    else onStatus("offline");
  };
  return () => source.close();
}

export const sendClip = text => post("/clip", text);
export const uploadFile = file => post("/up?name=" + encodeURIComponent(file.name), file);
// Deleting moves to the bin for 10 minutes (state.bin), where entries are restored or purged.
export const deleteClip = id => post("/del?clip=" + encodeURIComponent(id));
export const deleteFile = name => post("/del?file=" + encodeURIComponent(name));
export const clearAll = () => post("/clear");
// `text`: the edited command, restored as a new one (the page never sends an emptied one).
export const restore = (id, text) => post("/undo?deleted=" + encodeURIComponent(id), text);
export const restoreAll = () => post("/undo");
export const purge = id => post("/purge?deleted=" + encodeURIComponent(id));
// Ends the session of this browser (sign-in modes only); its other live pages follow.
export const logout = () => post("/auth/logout");

export const fileUrl = name => "/f/" + encodeURIComponent(name);
