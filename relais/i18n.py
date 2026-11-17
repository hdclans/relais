"""User-facing texts in the language chosen at install (RELAIS_LANG).

locales/<lang>.json holds both the server texts ("server") and the interface texts
("ui", bundled into web/static/app.js), so a translation lives in one file.
"""

import json

from .config import LOCALES, MB


def load(lang):
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


class Texts:
    """Server texts of one language: `texts("too_large", max="1 MB")`."""

    def __init__(self, lang):
        self.lang = lang
        self.texts = load(lang)["server"]

    def __call__(self, key, **values):
        text = self.texts[key]
        return text.format(**values) if isinstance(text, str) else text

    def size(self, n):
        """A byte count for people: "512 o", "1,5 Mo" in French, "1.5 MB" in English."""
        b, kb, mb = self.texts["units"]
        if n < 1024:
            return f"{n} {b}"
        size = f"{n / MB:.1f} {mb}" if n >= MB else f"{n / 1024:.1f} {kb}"
        return size.replace(".", ",") if self.lang == "fr" else size
