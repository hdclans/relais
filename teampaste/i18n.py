"""User-facing texts, in the language TEAMPASTE_LANG sets or, with "auto", in the one of each browser.

locales/<lang>.json holds both the server texts ("server") and the interface texts
("ui", bundled into web/static/app.js), so a translation lives in one file.
"""

import json

from .assets import assets
from .config import LANGUAGES, MB

COOKIE = "teampaste_lang"  # the language picked in the page (web/static/shared.js)


def load(lang):
    return json.loads(assets()[f"locales/{lang}.json"])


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


def preferred(accept):
    """The language an Accept-Language header puts first among ours, None when it names none."""
    best, weight = None, 0
    for item in accept.lower().split(","):
        tag, _, quality = item.partition(";")
        lang = tag.strip().partition("-")[0]
        try:
            q = float(quality.strip()[2:]) if quality.strip() else 1
        except ValueError:
            continue
        if lang in LANGUAGES and q > weight:
            best, weight = lang, q
    return best


class Languages:
    """The texts of every language, and which one a request gets."""

    def __init__(self, setting):
        self.auto = setting == "auto"
        self.texts = {lang: Texts(lang) for lang in LANGUAGES}
        self.default = self.texts[LANGUAGES[0] if self.auto else setting]  # for the log and scripts too

    def pick(self, chosen, accept):
        """The language picked in the page, else the browser's, else the first of LANGUAGES."""
        if not self.auto:
            return self.default
        return self.texts.get(chosen) or self.texts.get(preferred(accept)) or self.default

    def other(self, texts):
        """The texts the page offers to switch to, None when the language is set."""
        return next(t for t in self.texts.values() if t is not texts) if self.auto else None
