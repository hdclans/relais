"""teampaste.pyz, TeamPaste in one file, and what changes when it runs from there."""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from check_single_file import check, free_port
from helpers import ROOT

from teampaste import __main__, storage
from teampaste.assets import single_file
from teampaste.config import Config
from teampaste.server import Server

sys.path.insert(0, str(ROOT / "deploy"))
from bundle import build


class BundleTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="teampaste-bundle-"))
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_runs_alone_with_its_data_next_to_it(self):
        self.assertIn("Close this window or press Ctrl+C to stop.", check(build(self.folder / "teampaste.pyz")))

    def test_same_sources_same_bytes(self):
        first, second = (build(self.folder / name).read_bytes() for name in ("a.pyz", "b.pyz"))
        self.assertEqual(first, second)

    def test_data_folder(self):
        self.assertIsNone(single_file())
        self.assertEqual(Config().data, ROOT / "data")
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "executable", str(self.folder / "teampaste.exe")):
            self.assertEqual(Config().data, (self.folder / "teampaste-data").resolve())


class PortTest(unittest.TestCase):
    """The system refuses the usual port to someone who is not root."""

    def setUp(self):
        self.data = Path(tempfile.mkdtemp(prefix="teampaste-port-"))
        self.addCleanup(shutil.rmtree, self.data, True)
        self.config = Config(host="127.0.0.1", port=789, data=self.data)
        start = Server.__init__

        def refuse_low_ports(server, config):
            if config.port < 1024:
                raise PermissionError(13, "Permission denied")
            start(server, config)

        for patch in (mock.patch.object(Server, "__init__", refuse_low_ports),
                      mock.patch.object(__main__, "FREE_PORT", free_port())):
            patch.start()
            self.addCleanup(patch.stop)

    def open(self, alone, **env):
        with mock.patch.object(__main__, "single_file", return_value=alone), mock.patch.dict(os.environ, env):
            if not env:
                os.environ.pop("TEAMPASTE_PORT", None)
            return __main__.open_server(self.config)

    def test_the_single_file_takes_a_free_port(self):
        server = self.open(self.data / "teampaste.pyz")
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[1], __main__.FREE_PORT)

    def test_a_port_asked_for_is_never_replaced(self):
        for alone, env in ((None, {}), (self.data / "teampaste.pyz", {"TEAMPASTE_PORT": "789"})):
            with self.subTest(alone=alone), self.assertRaises(SystemExit) as stop:
                self.open(alone, **env)
            self.assertIn("port 789 needs root here; set TEAMPASTE_PORT", str(stop.exception))


class WelcomeTest(unittest.TestCase):
    def test_addresses(self):
        server = mock.Mock(tls=None, server_address=("0.0.0.0", 8789))
        for host, address, expected in (("0.0.0.0", "192.168.1.20", True), ("127.0.0.1", "192.168.1.20", False),
                                        ("0.0.0.0", None, False)):
            server.config.host = host
            out = io.StringIO()
            with mock.patch.object(__main__, "lan_address", return_value=address), contextlib.redirect_stdout(out), \
                    mock.patch.object(__main__.webbrowser, "open"):
                __main__.welcome(server)
            self.assertIn("http://localhost:8789", out.getvalue())
            self.assertEqual("http://192.168.1.20:8789" in out.getvalue(), expected, (host, address))


class WindowsNamesTest(unittest.TestCase):
    def test_names_windows_would_not_keep(self):
        with mock.patch.object(storage, "WINDOWS", True):
            for name, kept in (("a:b.txt", "a_b.txt"), ("note.txt:hidden", "note.txt_hidden"), ("con", "con_"),
                               ("NUL.txt", "NUL_.txt"), ("com1.log", "com1_.log"), ("lpt9 .txt", "lpt9_ .txt"),
                               ("console.txt", "console.txt"), ("fin. . ", "fin"), ("C:\\dossier\\x?.txt", "x_.txt"),
                               ("...", "file"), ('<>"|*', "_____")):
                self.assertEqual(storage.safe_name(name), kept, name)

    def test_other_systems_keep_them(self):
        with mock.patch.object(storage, "WINDOWS", False):
            self.assertEqual(storage.safe_name("a:b?.txt"), "a:b?.txt")


if __name__ == "__main__":
    unittest.main()
