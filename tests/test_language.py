"""RELAIS_LANG: every text exists in both languages."""

import re
import unittest

from relais.i18n import Texts, load

PLACEHOLDER = re.compile(r"\{(\w+)\}")


class TextsTest(unittest.TestCase):
    def test_both_languages_have_the_same_texts(self):
        fr, en = load("fr"), load("en")
        self.assertEqual(sorted(fr), ["server"])
        for part in fr:
            self.assertEqual(sorted(fr[part]), sorted(en[part]), part)
            for key, text in fr[part].items():
                if isinstance(text, str):
                    self.assertEqual(set(PLACEHOLDER.findall(text)), set(PLACEHOLDER.findall(en[part][key])), key)

    def test_sizes(self):
        fr, en = Texts("fr"), Texts("en")
        self.assertEqual([fr.size(n) for n in (512, 1536, 3 * 1024 * 1024)], ["512 o", "1,5 Ko", "3,0 Mo"])
        self.assertEqual(en.size(1536), "1.5 KB")


if __name__ == "__main__":
    unittest.main()
