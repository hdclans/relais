// Interface texts in the language the server chose (TEAMPASTE_LANG, or the browser's) and wrote into <html lang>.
// <html data-other> names the one the page offers to switch to, if any (web/static/shared.js).
// Texts live in locales/<lang>.json, next to the server's own.
import fr from "../../../locales/fr.json";
import en from "../../../locales/en.json";

const languages = { fr, en };
const root = document.documentElement;

export const lang = root.lang === "en" ? "en" : "fr";
export const otherLanguage = root.dataset.other;
export const otherLanguageName = languages[otherLanguage]?.server.language;
const texts = languages[lang].ui;

export function t(key, values = {}) {
  return texts[key].replace(/\{(\w+)\}/g, (_, name) => values[name]);
}

export const units = texts.units;
export const locale = lang === "en" ? "en-GB" : "fr-FR";

// "3 commandes", "1 file"...
export const count = (n, word) => t(n > 1 ? word + "s" : word, { n });
