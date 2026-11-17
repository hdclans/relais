"""Starting Relais: `python3 -m relais`."""

import contextlib
import io
import os
import shutil
import socket
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts the project on sys.path)

from relais.__main__ import main
from relais.server import Server


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class MainTest(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp(prefix="relais-main-")
        self.addCleanup(shutil.rmtree, self.data, True)
        umask = os.umask(0o022)
        os.umask(umask)
        self.addCleanup(os.umask, umask)

    def env(self, **values):
        return mock.patch.dict(os.environ, {"RELAIS_DIR": self.data, "RELAIS_HOST": "127.0.0.1", **values})

    def test_bad_setting_stops_the_start(self):
        with self.env(RELAIS_LANG="de"), self.assertRaises(SystemExit) as stop:
            main()
        self.assertEqual(str(stop.exception), "RELAIS_LANG must be one of: fr, en")

    def test_starts_then_stops_on_ctrl_c(self):
        out = io.StringIO()
        with self.env(RELAIS_PORT=str(free_port())), contextlib.redirect_stdout(out), \
                mock.patch.object(Server, "serve_forever", side_effect=KeyboardInterrupt):
            main()
        self.assertRegex(out.getvalue(), r"Relais [\d.]+ listening on http://127\.0\.0\.1:\d+")

    def test_port_in_use(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            port = busy.getsockname()[1]
            with self.env(RELAIS_PORT=str(port)), self.assertRaises(SystemExit) as stop:
                main()
        self.assertTrue(str(stop.exception).startswith("cannot start:"))


if __name__ == "__main__":
    unittest.main()
