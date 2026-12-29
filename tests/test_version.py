"""One version number everywhere it is written."""

import json
import re
import unittest

from helpers import ROOT

from teampaste import __version__


class VersionTest(unittest.TestCase):
    def test_same_version_everywhere(self):
        read = lambda name: (ROOT / name).read_text(encoding="utf-8")  # noqa: E731
        found = {
            "pyproject.toml": re.search(r'^version = "([^"]+)"', read("pyproject.toml"), re.M).group(1),
            "CHANGELOG.md": re.search(r"^## (\d\S*)", read("CHANGELOG.md"), re.M).group(1),
            "ui/package.json": json.loads(read("ui/package.json"))["version"],
        }
        for readme in ("README.md", "README.fr.md"):
            text = read(readme)
            found[readme + " badge"] = re.search(r"badge/version-([\d.]+)-", text).group(1)
            found[readme + " install"] = re.search(r"--branch v([\d.]+)", text).group(1)
        self.assertEqual(found, {name: __version__ for name in found})


if __name__ == "__main__":
    unittest.main()
