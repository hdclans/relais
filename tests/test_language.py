"""RELAIS_LANG: every text exists in both languages, and the pages follow the setting."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, ServerTestCase

from relais.i18n import Texts, load
from relais.storage import MAX_CLIP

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

    def start(self, *command):
        env = {**os.environ, "RELAIS_LANG": "de", "RELAIS_DIR": tempfile.mkdtemp(prefix="relais-lang-")}
        try:
            return subprocess.run([sys.executable, *command], cwd=ROOT, env=env,
                                  capture_output=True, text=True, timeout=10)
        finally:
            shutil.rmtree(env["RELAIS_DIR"], ignore_errors=True)

    def test_unknown_language_refused_at_start(self):
        run = self.start("-m", "relais")
        self.assertEqual(run.returncode, 1)
        self.assertIn("RELAIS_LANG must be one of: fr, en", run.stderr)


class PagesTest(ServerTestCase):
    def test_english(self):
        self.server.texts = Texts("en")
        try:
            status, body, _ = self.request("GET", "/", browser=False)
            self.assertIn(b'<html lang="en">', body)
            self.assertIn(b"<p id=\"status\">Browser check</p>", body)
            self.assertIn(b'data-failed="The check failed. Reload the page."', body)
            self.assertNotIn(b"{{", body)
            self.assertIn(b'<html lang="en">', self.request("GET", "/")[1])
            self.assertEqual(self.request("GET", "/api", browser=False)[1],
                             b"check required: open Relais in a browser\n")
            self.assertIn(b"too large (max 256.0 KB)", self.request("POST", "/clip", b"x" * (MAX_CLIP + 1))[1])
        finally:
            self.server.texts = Texts("fr")
        status, body, _ = self.request("GET", "/", browser=False)
        self.assertIn(b'<html lang="fr">', body)
        self.assertIn("<p id=\"status\">Vérification navigateur</p>".encode(), body)


if __name__ == "__main__":
    unittest.main()
