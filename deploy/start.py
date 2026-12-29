"""First file run in relais.pyz and relais.exe. Kept readable by any Python, to name the version needed."""

import sys

if sys.version_info < (3, 9):
    sys.exit("Relais needs Python 3.9 or later, not " + sys.version.split()[0])

from relais.__main__ import main  # noqa: E402

try:
    main()
except SystemExit as stop:
    # Opened with a double click, the window would close before the reason can be read.
    if getattr(sys, "frozen", False) and stop.code and sys.stdin and sys.stdin.isatty():
        print(stop.code)
        input("Press Enter to close.")
    raise
