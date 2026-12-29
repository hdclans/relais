"""Build teampaste.pyz, TeamPaste in one file that any Python 3.9 or later runs: python3 deploy/bundle.py [target]

The same sources give the same bytes on any computer, so anyone can rebuild a release and compare its
checksum. That is why nothing is compressed: the result would depend on the zlib of each Python.
"""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = {"teampaste": "*.py", "locales": "*.json", "web": "*"}
SHEBANG = b"#!/usr/bin/env python3\n"


def content():
    """(name in the bundle, file on disk), in a fixed order."""
    yield "__main__.py", ROOT / "deploy" / "start.py"
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        yield name, ROOT / name
    for folder, pattern in FOLDERS.items():
        paths = (path for path in (ROOT / folder).rglob(pattern) if path.is_file())
        yield from sorted((path.relative_to(ROOT).as_posix(), path) for path in paths)


def build(target):
    with target.open("wb") as out:
        out.write(SHEBANG)
        with zipfile.ZipFile(out, "w") as bundle:
            for name, path in content():
                entry = zipfile.ZipInfo(name)  # dated 1980, whatever the date of the file
                entry.create_system = 3        # as made on Unix, whatever the machine
                entry.external_attr = 0o644 << 16
                bundle.writestr(entry, path.read_bytes())
    target.chmod(0o755)
    return target


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "teampaste.pyz"
    target.parent.mkdir(parents=True, exist_ok=True)
    print(build(target))
