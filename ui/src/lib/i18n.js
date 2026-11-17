// Interface texts in the language chosen when the service is installed (RELAIS_LANG).
// The server writes it into <html lang>, so the page itself never offers a language switch.
// Texts live in locales/<lang>.json, next to the server's own.
import fr from "../../../locales/fr.json";
import en from "../../../locales/en.json";

export const lang = document.documentElement.lang === "en" ? "en" : "fr";
const texts = (lang === "en" ? en : fr).ui;

export function t(key, values = {}) {
  return texts[key].replace(/\{(\w+)\}/g, (_, name) => values[name]);
}

export const units = texts.units;
export const locale = lang === "en" ? "en-GB" : "fr-FR";

// "3 commandes", "1 file"...
export const count = (n, word) => t(n > 1 ? word + "s" : word, { n });
