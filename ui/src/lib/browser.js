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

// Shared files that can go to the clipboard instead of being downloaded. Browsers only hold
// text and images there, and images only in a secure context (https).
const TEXT_FILES = /\.(txt|log|csv|tsv|json|xml|ya?ml|ini|cfg|conf|toml|reg|inf|ps1|psm1|psd1|bat|cmd|vbs|sh|py|sql|md|html?|css|js)$/i;
const IMAGE_FILES = /\.(png|jpe?g|gif|webp|bmp)$/i;
const MAX_TEXT = 1024 * 1024;
const MAX_IMAGE = 20 * 1024 * 1024;  // a full-screen capture takes a few MB
const canCopyImages = Boolean(window.isSecureContext && window.ClipboardItem && navigator.clipboard?.write);

export const hasPreview = (name, size) => IMAGE_FILES.test(name) && size <= MAX_IMAGE;

export function copyKind(name, size) {
  if (TEXT_FILES.test(name) && size <= MAX_TEXT) return "text";
  return canCopyImages && hasPreview(name, size) ? "image" : null;
}

// What Ctrl+V shares as files, or null when the paste is only text. Office programs put a picture next to
// the text they copy: the text wins, unless the paste is aimed at the files (`preferFiles`).
export function pastedFiles(e, preferFiles) {
  const data = e.clipboardData;
  if (!data?.files.length) return null;
  const inField = Boolean(e.target.closest?.("textarea, input"));
  if (data.types.includes("text/plain") && (inField || !preferFiles)) return null;
  return [...data.files].map(named);
}

// Browsers call every pasted capture "image.png": the date and time tell them apart in the list.
function named(file) {
  if (file.name !== "image.png") return file;
  const now = new Date();
  const local = new Date(now - now.getTimezoneOffset() * 60_000).toISOString();
  return new File([file], `image ${local.slice(0, 19).replace("T", " ").replaceAll(":", "-")}.png`, { type: file.type });
}

// Windows scripts are often UTF-16 (PowerShell 5 Out-File) or ANSI rather than UTF-8.
function decodeText(buffer) {
  const bytes = new Uint8Array(buffer);
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return new TextDecoder("utf-16le").decode(bytes);
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return new TextDecoder("utf-16be").decode(bytes);
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

// Plain http:// has no navigator.clipboard: a hidden text field and execCommand keep
// newlines and tabs exactly.
function copyText(text) {
  const field = document.createElement("textarea");
  field.value = text;
  field.readOnly = true;
  field.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0";
  document.body.append(field);
  field.select();
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    // unsupported: reported as a failed copy
  }
  field.remove();
  return copied;
}

async function pngBlob(blob) {
  if (blob.type === "image/png") return blob;
  const bitmap = await createImageBitmap(blob);
  const canvas = document.createElement("canvas");
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  canvas.getContext("2d").drawImage(bitmap, 0, 0);
  return new Promise(resolve => canvas.toBlob(resolve, "image/png"));
}

// Copy a shared file's content; true on success.
export async function copyFile(url, kind) {
  try {
    if (kind === "image") {
      // The item is created at once, inside the click, with the image still loading.
      const png = fetch(url).then(res => res.blob()).then(pngBlob);
      await navigator.clipboard.write([new ClipboardItem({ "image/png": png })]);
      return true;
    }
    const res = await fetch(url);
    if (!res.ok) return false;
    const text = decodeText(await res.arrayBuffer());
    if (window.isSecureContext && navigator.clipboard) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch {
        // refused: try the hidden text field
      }
    }
    return copyText(text);
  } catch {
    return false;
  }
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
