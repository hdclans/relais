"""Sessions and the shared password (teampaste.auth), without a browser."""

import contextlib
import dataclasses
import io
import json
import shutil
import stat
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from helpers import PRIVATE

from teampaste import auth
from teampaste.auth import Sessions, fingerprint, password_matches
from teampaste.config import Config
from teampaste.server import Server

PASSWORD = "Réseau du 3e étage"  # noqa: S105  (test value)


class DataDirectory(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp(prefix="teampaste-auth-"))
        self.addCleanup(shutil.rmtree, self.data, True)
        self.path = self.data / "sessions.json"


class SessionsTest(DataDirectory):
    def sessions(self, ttl=3600, settings="same"):
        return Sessions(self.path, ttl, settings)

    def test_random_tokens_open_their_own_session(self):
        sessions = self.sessions()
        ana, shared = sessions.create("ana@corp.fr"), sessions.create()
        self.assertGreaterEqual(len(ana), 43)
        self.assertNotEqual(ana, shared)
        self.assertEqual((sessions.find(ana), sessions.find(shared)), ("ana@corp.fr", ""))
        for unknown in ("", ana[:-1], ana + "x", auth.digest(ana), "é", "\udce9"):
            self.assertIsNone(sessions.find(unknown))
        sessions.revoke(ana)
        sessions.revoke("unknown")
        self.assertEqual((sessions.find(ana), sessions.find(shared)), (None, ""))

    def test_file_is_private_and_opens_nothing(self):
        token = self.sessions().create("ana@corp.fr")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), PRIVATE)
        self.assertNotIn(token, self.path.read_text())
        self.assertEqual([p.name for p in self.data.iterdir()], ["sessions.json"])  # no temporary file left

    def test_survives_a_restart(self):
        sessions = self.sessions()
        kept, ended = sessions.create("ana@corp.fr"), sessions.create()
        sessions.revoke(ended)
        again = self.sessions()
        self.assertEqual((again.find(kept), again.find(ended)), ("ana@corp.fr", None))

    def test_other_settings_sign_everyone_out_for_good(self):
        token = self.sessions().create()
        self.assertIsNone(self.sessions(settings="other").find(token))
        self.assertIsNone(self.sessions().find(token))  # back to the first settings: still out

    def test_end_is_fixed_at_sign_in(self):
        sessions = self.sessions(ttl=100)
        token, now = sessions.create(), time.time()
        with mock.patch("teampaste.auth.time.time", lambda: now + 99):
            self.assertEqual(sessions.find(token), "")
        with mock.patch("teampaste.auth.time.time", lambda: now + 101):
            self.assertIsNone(sessions.find(token))  # being used did not push the end back
            self.assertIsNone(self.sessions(ttl=100).find(token))

    def test_shorter_setting_applies_to_open_sessions(self):
        token, now = self.sessions(ttl=1000).create(), time.time()
        shorter, longer = self.sessions(ttl=10), self.sessions(ttl=5000)
        with mock.patch("teampaste.auth.time.time", lambda: now + 11):
            self.assertIsNone(shorter.find(token))
            self.assertIsNone(longer.find(token))  # the shorter end was kept

    def test_damaged_files_start_empty(self):
        end = time.time() + 1000
        entries = ("[]", '{"a": 1}', '{"a": ["", "x"]}', '{"a": ["", NaN]}', '{"a": ["", 1' + "0" * 400 + "]}")
        for damaged in ("", "{", "[]", "null", '{"settings": "same"}', "[" * 100_000,
                        json.dumps({"sessions": {auth.digest("known"): ["", end]}}),
                        *(f'{{"settings": "same", "sessions": {entry}}}' for entry in entries)):
            self.path.write_text(damaged)
            sessions = self.sessions()
            self.assertEqual(sessions.sessions, {}, damaged[:60])
            self.assertEqual(sessions.find(sessions.create()), "")
        self.path.write_bytes(b"\xff\xfe")
        self.assertEqual(self.sessions().sessions, {})

    def test_oldest_leaves_first(self):
        sessions = self.sessions()
        sessions.max = 3
        tokens = [sessions.create(str(i)) for i in range(4)]
        self.assertEqual([sessions.find(token) for token in tokens], [None, "1", "2", "3"])

    def test_prune_forgets_ended_sessions(self):
        sessions = self.sessions(ttl=10)
        old, now = sessions.create(), time.time()
        sessions.ttl = 100
        kept = sessions.create()
        written = self.path.stat().st_mtime_ns
        sessions.prune()
        self.assertEqual(self.path.stat().st_mtime_ns, written)  # nothing ended, nothing written
        with mock.patch("teampaste.auth.time.time", lambda: now + 50):
            sessions.prune()
        self.assertEqual(list(sessions.sessions), [auth.digest(kept)])
        self.assertNotIn(auth.digest(old), self.path.read_text())

    def test_disk_failure_never_brings_a_session_back(self):
        """The file cannot be written: it goes, so the session ended here is not in it at the next start."""
        sessions, out = self.sessions(), io.StringIO()
        ended, kept = sessions.create(), sessions.create()
        with mock.patch("teampaste.auth.write_private", side_effect=OSError("disk full")), \
                contextlib.redirect_stdout(out):
            sessions.revoke(ended)
        self.assertIn("sessions not saved", out.getvalue())
        self.assertEqual((sessions.find(ended), sessions.find(kept)), (None, ""))
        self.assertFalse(self.path.exists())
        self.assertIsNone(self.sessions().find(ended))


class SettingsTest(DataDirectory):
    def oidc(self, **values):
        return Config(**{"data": self.data, "auth": "oidc", "url": "https://teampaste.corp.fr",
                         "oidc_issuer": "https://sso.corp.fr", "oidc_client_id": "teampaste",
                         "oidc_client_secret": "s", "oidc_allow": frozenset({"@corp.fr", "eve@x.fr"}), **values})

    def test_fingerprint_follows_who_gets_in(self):
        config = self.oidc()
        prints = [fingerprint(c) for c in (
            config, self.oidc(oidc_issuer="https://other.corp.fr"), self.oidc(oidc_client_id="other"),
            self.oidc(oidc_allow=frozenset({"@corp.fr"})), self.oidc(oidc_groups=frozenset({"staff"})),
            *(Config(data=self.data, auth="password", password=password) for password in (PASSWORD, "another one")))]
        self.assertEqual(len(set(prints)), len(prints))
        self.assertEqual(fingerprint(self.oidc(**{"oidc_client_secret": "renewed"}, session=5)), prints[0])
        self.assertEqual(fingerprint(Config(data=self.data, auth="password", password=PASSWORD)), prints[5])

    def test_password_fingerprint_is_slow_and_salted(self):
        config = Config(data=self.data, auth="password", password=PASSWORD)
        with mock.patch("teampaste.auth.hashlib.pbkdf2_hmac", return_value=b"x") as slow:
            fingerprint(config)
        _, password, salt, rounds = slow.call_args[0]
        self.assertEqual((password, salt.hex()), (PASSWORD.encode(), (self.data / "secret").read_text()))
        self.assertGreaterEqual(rounds, 600_000)
        first = fingerprint(config)
        (self.data / "secret").unlink()  # another install with the same password
        self.assertNotEqual(fingerprint(config), first)

    def test_password_matches(self):
        config = Config(password=PASSWORD)
        self.assertTrue(password_matches(config, PASSWORD.encode()))
        for given in (b"", PASSWORD.encode()[:-1], PASSWORD.encode() + b"\n", PASSWORD.encode("latin-1"), b"\xff\x00"):
            self.assertFalse(password_matches(config, given))
        self.assertFalse(password_matches(Config(), b""))  # no password set: nothing matches
        self.assertTrue(password_matches(Config(password=b"caf\xe9 au lait".decode("utf-8", "surrogateescape")),
                                         b"caf\xe9 au lait"))

    def test_sessions_survive_a_restart_of_the_server(self):
        config = Config(data=self.data, auth="password", password=PASSWORD)

        def restart(config):
            server = Server(config, ("127.0.0.1", 0))
            server.server_close()
            return server.sessions

        token = restart(config).create()
        self.assertEqual(restart(config).find(token), "")
        self.assertIsNone(restart(dataclasses.replace(config, password=PASSWORD + "!")).find(token))
        self.assertIsNone(restart(config).find(token))

        token = restart(config).create()
        self.assertIsNone(restart(Config(data=self.data)))  # no mode, no session to look up
        self.assertFalse(self.path.exists())
        self.assertIsNone(restart(config).find(token))  # the password is back, the sessions are not


if __name__ == "__main__":
    unittest.main()
