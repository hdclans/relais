"""Starting Relais: `python3 -m relais`."""

import contextlib
import io
import os
import shutil
import socket
import tempfile
import unittest
from unittest import mock

from helpers import CERT, KEY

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

    def start(self, **values):
        """What a start prints."""
        out = io.StringIO()
        with self.env(RELAIS_PORT=str(free_port()), **values), contextlib.redirect_stdout(out), \
                mock.patch.object(Server, "serve_forever", side_effect=KeyboardInterrupt):
            main()
        return out.getvalue()

    def test_bad_setting_stops_the_start(self):
        with self.env(RELAIS_LANG="de"), self.assertRaises(SystemExit) as stop:
            main()
        self.assertEqual(str(stop.exception), "RELAIS_LANG must be one of: fr, en")

    def test_starts_then_stops_on_ctrl_c(self):
        self.assertRegex(self.start(), r"Relais [\d.]+ listening on http://127\.0\.0\.1:\d+")

    def test_warns_when_the_password_travels_in_clear(self):
        password = {"RELAIS_AUTH": "password", "RELAIS_PASSWORD": "twelve chars"}
        lines = self.start(**password).splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].startswith("warning: the password travels in clear"))
        self.assertNotIn("RELAIS_URL", lines[1])  # refused in this mode
        self.assertNotIn("twelve chars", "".join(lines))
        self.assertNotIn("warning", self.start(**password, RELAIS_TLS_CERT=CERT, RELAIS_TLS_KEY=KEY))
        self.assertNotIn("warning", self.start())

    def test_says_when_every_account_gets_in(self):
        oidc = {"RELAIS_AUTH": "oidc", "RELAIS_URL": "https://relais.corp.fr",
                "RELAIS_OIDC_ISSUER": "https://sso.corp.fr", "RELAIS_OIDC_CLIENT_ID": "relais",
                "RELAIS_OIDC_CLIENT_SECRET": "s3cret of the tests"}
        self.assertIn("every account that https://sso.corp.fr signs in has access", self.start(**oidc))
        for name, value in (("RELAIS_OIDC_ALLOW", "@corp.fr"), ("RELAIS_OIDC_GROUPS", "staff")):
            self.assertNotIn("every account", self.start(**oidc, **{name: value}))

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
