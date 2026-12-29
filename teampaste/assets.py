"""The files TeamPaste comes with, web/ and locales/, wherever it runs from: an install folder, the single
file teampaste.pyz, or teampaste.exe. Read once at start, so an update under a running server never mixes versions.
"""

import sys
import zipfile
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # install folder, teampaste.pyz itself, or where teampaste.exe unpacks
FOLDERS = ("web/", "locales/")


def single_file():
    """The one file TeamPaste runs as (teampaste.pyz, teampaste.exe), or None in an install folder."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    return ROOT if ROOT.is_file() else None


@cache
def assets():
    """Content of every file, by its path from the root: "web/static/app.js"."""
    if ROOT.is_file():
        with zipfile.ZipFile(ROOT) as bundle:
            return {name: bundle.read(name) for name in bundle.namelist() if name.startswith(FOLDERS)}
    return {path.relative_to(ROOT).as_posix(): path.read_bytes()
            for folder in FOLDERS for path in (ROOT / folder).rglob("*") if path.is_file()}
