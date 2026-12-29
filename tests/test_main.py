"""Starting TeamPaste: `python3 -m teampaste`."""

import contextlib
import io
import os
import shutil
import socket
import tempfile
import unittest
from unittest import mock

from helpers import CERT, KEY

from teampaste.__main__ import main
from teampaste.server import Server


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class MainTest(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp(prefix="teampaste-main-")
        self.addCleanup(shutil.rmtree, self.data, True)
        umask = os.umask(0o022)
        os.umask(umask)
        self.addCleanup(os.umask, umask)

    def env(self, **values):
        return mock.patch.dict(os.environ, {"TEAMPASTE_DIR": self.data, "TEAMPASTE_HOST": "127.0.0.1", **values})

    def start(self, **values):
        """What a start prints."""
        out = io.StringIO()
        with self.env(TEAMPASTE_PORT=str(free_port()), **values), contextlib.redirect_stdout(out), \
                mock.patch.object(Server, "serve_forever", side_effect=KeyboardInterrupt):
            main()
        return out.getvalue()

    def test_bad_setting_stops_the_start(self):
        with self.env(TEAMPASTE_LANG="de"), self.assertRaises(SystemExit) as stop:
            main()
        self.assertEqual(str(stop.exception), "TEAMPASTE_LANG must be one of: auto, fr, en")

    def test_starts_then_stops_on_ctrl_c(self):
        self.assertRegex(self.start(), r"TeamPaste [\d.]+ listening on http://127\.0\.0\.1:\d+")

    def test_warns_when_the_token_travels_in_clear(self):
        token = {"TEAMPASTE_TOKEN": "token-of-the-tests"}
        lines = self.start(**token).splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].startswith("warning: the token travels in clear"))
        self.assertNotIn(token["TEAMPASTE_TOKEN"], "".join(lines))
        self.assertNotIn("warning", self.start(**token, TEAMPASTE_TLS_CERT=CERT, TEAMPASTE_TLS_KEY=KEY))
        self.assertNotIn("warning", self.start())

    def test_says_when_every_account_gets_in(self):
        oidc = {"TEAMPASTE_AUTH": "oidc", "TEAMPASTE_URL": "https://teampaste.corp.fr",
                "TEAMPASTE_OIDC_ISSUER": "https://sso.corp.fr", "TEAMPASTE_OIDC_CLIENT_ID": "teampaste",
                "TEAMPASTE_OIDC_CLIENT_SECRET": "s3cret of the tests"}
        self.assertIn("every account that https://sso.corp.fr signs in has access", self.start(**oidc))
        for name, value in (("TEAMPASTE_OIDC_ALLOW", "@corp.fr"), ("TEAMPASTE_OIDC_GROUPS", "staff")):
            self.assertNotIn("every account", self.start(**oidc, **{name: value}))

    def test_port_in_use(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            port = busy.getsockname()[1]
            with self.env(TEAMPASTE_PORT=str(port)), self.assertRaises(SystemExit) as stop:
                main()
        self.assertTrue(str(stop.exception).startswith("cannot start:"))


if __name__ == "__main__":
    unittest.main()
