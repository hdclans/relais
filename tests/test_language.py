"""TEAMPASTE_LANG: every text exists in both languages, and pages follow the setting or, with "auto", the browser."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, ServerTestCase

from teampaste.i18n import Languages, Texts, load, preferred
from teampaste.storage import MAX_CLIP

PLACEHOLDER = re.compile(r"\{(\w+)\}")


class TextsTest(unittest.TestCase):
    def test_both_languages_have_the_same_texts(self):
        fr, en = load("fr"), load("en")
        self.assertEqual(sorted(fr), ["server", "ui"])
        for part in fr:
            self.assertEqual(sorted(fr[part]), sorted(en[part]), part)
            for key, text in fr[part].items():
                if isinstance(text, str):
                    self.assertEqual(set(PLACEHOLDER.findall(text)), set(PLACEHOLDER.findall(en[part][key])), key)

    def test_sizes(self):
        fr, en = Texts("fr"), Texts("en")
        self.assertEqual([fr.size(n) for n in (512, 1536, 3 * 1024 * 1024)], ["512 o", "1,5 Ko", "3,0 Mo"])
        self.assertEqual(en.size(1536), "1.5 KB")

    def test_preferred(self):
        for accept, lang in (
                ("fr-FR,fr;q=0.9,en;q=0.8", "fr"), ("en-US,en;q=0.9,fr;q=0.8", "en"), ("de-DE,de;q=0.9,en;q=0.5", "en"),
                ("en;q=0.3, fr;q=0.7", "fr"), ("EN", "en"), ("de,es;q=0.5", None), ("", None), ("*", None),
                ("en;q=0", None), ("en;q=x,fr;q=0.1", "fr"), ("english", None), (";;;,,=", None)):
            self.assertEqual(preferred(accept), lang, accept)

    def start(self, *command):
        env = {**os.environ, "TEAMPASTE_LANG": "de", "TEAMPASTE_DIR": tempfile.mkdtemp(prefix="teampaste-lang-")}
        try:
            return subprocess.run([sys.executable, *command], cwd=ROOT, env=env,
                                  capture_output=True, text=True, timeout=10)
        finally:
            shutil.rmtree(env["TEAMPASTE_DIR"], ignore_errors=True)

    def test_unknown_language_refused_at_start(self):
        run = self.start("-m", "teampaste")
        self.assertEqual(run.returncode, 1)
        self.assertIn("TEAMPASTE_LANG must be one of: auto, fr, en", run.stderr)


class PagesTest(ServerTestCase):
    def test_english(self):
        self.server.languages = Languages("en")
        try:
            status, body, _ = self.request("GET", "/", browser=False)
            self.assertIn(b'<html lang="en">', body)
            self.assertIn(b"<p id=\"status\">Browser check</p>", body)
            self.assertIn(b'data-failed="The check failed. Reload the page."', body)
            self.assertNotIn(b"{{", body)
            page = self.request("GET", "/", headers={
                "Accept-Language": "fr", "Cookie": f"{self.cookie}; teampaste_lang=fr"})[1]
            self.assertIn(b'<html lang="en" ', page)  # set: neither the browser nor a cookie changes it
            self.assertIn(b'data-other=""', page)
            self.assertEqual(self.request("GET", "/api", browser=False)[1],
                             b"check required: open TeamPaste in a browser\n")
            self.assertIn(b"too large (max 256.0 KB)", self.request("POST", "/clip", b"x" * (MAX_CLIP + 1))[1])
        finally:
            self.server.languages = Languages("auto")
        status, body, _ = self.request("GET", "/", browser=False)
        self.assertIn(b'<html lang="fr">', body)
        self.assertIn("<p id=\"status\">Vérification navigateur</p>".encode(), body)

    def lang(self, accept=None, picked=None):
        headers = {} if accept is None else {"Accept-Language": accept}
        if picked is not None:
            headers["Cookie"] = f"{self.cookie}; teampaste_lang={picked}"
        page = self.request("GET", "/", headers=headers)[1].decode()
        return re.search(r'<html lang="(\w*)".* data-other="(\w*)">', page).groups()

    def test_auto(self):
        self.assertEqual(self.lang(), ("fr", "en"))  # the default setting, and French when the browser asks for neither
        self.assertEqual(self.lang("de"), ("fr", "en"))
        self.assertEqual(self.lang("en-GB,en;q=0.9"), ("en", "fr"))
        self.assertEqual(self.lang("en", picked="fr"), ("fr", "en"))
        self.assertEqual(self.lang("fr", picked="en"), ("en", "fr"))
        for odd in ("de", "", "../en", "<script>"):
            self.assertEqual(self.lang("en", picked=odd), ("en", "fr"), odd)

    def test_auto_reaches_every_reply(self):
        self.assertEqual(self.request("GET", "/f/none", headers={"Accept-Language": "en"})[1], b"not found\n")
        self.assertEqual(self.request("GET", "/f/none")[1], b"introuvable\n")

    def test_the_log_keeps_one_language(self):
        with self.log_lines() as lines:
            self.request("POST", "/clip", b"x" * 2048, headers={"Accept-Language": "en"})
        self.assertIn("clip 2,0 Ko", "".join(lines))


if __name__ == "__main__":
    unittest.main()
