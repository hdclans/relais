// Browser helpers: per-browser preferences and clipboard.

import { locale, units } from "./i18n.js";

export function loadPref(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function savePref(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // storage blocked (private window, policy): the preference only lasts for this page
  }
}

// Copy the text of an element. navigator.clipboard needs a secure context (https or
// localhost), so plain http:// LAN addresses fall back to execCommand. On failure the
// text stays selected, ready for Ctrl+C.
export async function copyElementText(el) {
  if (window.isSecureContext && navigator.clipboard) {
    try {
      await navigator.clipboard.writeText(el.textContent);
      return true;
    } catch {
      // refused (no focus, permission): fall back to the selection below
    }
  }
  const range = document.createRange();
  range.selectNodeContents(el);
  const selection = getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    // unsupported: the text stays selected for Ctrl+C
  }
  if (copied) selection.removeAllRanges();
  return copied;
}

const decimal = new Intl.NumberFormat(locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 });

// "93,8 Ko" in French, "93.8 KB" in English.
export function formatSize(bytes) {
  if (bytes == null) return "";
  const [b, kb, mb] = units;
  if (bytes < 1024) return `${bytes} ${b}`;
  if (bytes < 1024 * 1024) return `${decimal.format(bytes / 1024)} ${kb}`;
  return `${decimal.format(bytes / 1024 / 1024)} ${mb}`;
}

// "15:32" today, "18/11 15:32" before (seconds since the epoch, as the server sends them).
export function formatTime(seconds) {
  if (!seconds) return "";
  const date = new Date(seconds * 1000);
  const time = date.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  if (date.toDateString() === new Date().toDateString()) return time;
  return `${date.toLocaleDateString(locale, { day: "2-digit", month: "2-digit" })} ${time}`;
}
