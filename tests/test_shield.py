"""The shield: every suite again with loopback shielded, then the limits themselves."""

import socket
import time
import unittest

import test_access
import test_bin
import test_content
from helpers import ServerTestCase, Shielded

from relais.handler import STREAM_RETRY_MS
from relais.shield import BAN_SECONDS, EXEMPT


class ShieldedContentTest(Shielded, test_content.ContentTest):
    pass


class ShieldedBinTest(Shielded, test_bin.BinTest):
    pass


class ShieldedAccessTest(Shielded, test_access.AccessTest):
    pass


class ShieldTest(Shielded, ServerTestCase):
    @property
    def shield(self):
        return self.server.shield

    def test_write_rate_limit(self):
        self.shield.rates["write"] = (3, 0.5)
        for i in range(3):
            self.assertEqual(self.request("POST", "/clip", str(i).encode())[0], 200)
        status, body, headers = self.request("POST", "/clip", b"too fast")
        self.assertEqual(status, 429)
        self.assertEqual(headers["Retry-After"], "2")
        self.assertIn("réessayer dans 2 s", body.decode())
        self.assertNotIn("too fast", [c["t"] for c in self.state()["clips"]])
        self.assertEqual(self.upload("x.txt", b"x")[0], 200)  # files have their own, larger budget
        self.shield.rates["upload"] = (1, 0.5)
        self.assertEqual(self.upload("y.txt", b"x")[0], 200)
        self.assertEqual(self.upload("z.txt", b"x" * 1000)[0], 429)

    def test_waiting_out_limits_is_never_blocked(self):
        """The UI retries after Retry-After: hundreds of 429 in a minute must not block it."""
        self.shield.rates["write"] = (1, 0.001)
        self.assertEqual(self.request("POST", "/clip", b"x")[0], 200)
        for _ in range(self.shield.strike_limit * 5):
            self.assertEqual(self.request("POST", "/clip", b"x")[0], 429)
        self.assertEqual(self.shield.banned, {})
        for _ in range(self.shield.strike_limit * 5):  # a client ignoring 429 gets blocked in the end
            self.request("POST", "/clip", b"x")
        self.assertIn("127.0.0.1", self.shield.banned)

    def test_check_rate_limit(self):
        self.shield.rates["check"] = (2, 0.01)
        self.check_page_challenge()
        self.check_page_challenge()
        self.assertEqual(self.request("GET", "/", browser=False)[0], 429)
        self.assertEqual(self.request("GET", "/")[0], 200)  # a passed browser is not slowed down

    def test_blocked_after_refusals(self):
        self.shield.strike_limit = 6
        for path in ("/wp-admin", "/.env", "/phpmyadmin/"):
            self.assertEqual(self.request("GET", path)[0], 404)
        self.assertEqual(self.request("GET", "/api", browser=False)[0], 403)
        self.assertEqual(self.request("POST", "/clear", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.request("PUT", "/", b"")[0], 501)
        status, body, headers = self.request("GET", "/api")
        self.assertEqual(status, 403)
        self.assertIn("accès bloqué temporairement", body.decode())
        self.assertEqual(headers["Retry-After"], str(BAN_SECONDS))
        self.shield.exempt = list(EXEMPT)
        self.assertEqual(self.request("GET", "/api")[0], 200)  # exempt addresses are never blocked
        self.shield.exempt = []
        self.shield.banned["127.0.0.1"] = time.time() - 1  # the block ends by itself
        self.assertEqual(self.request("GET", "/api")[0], 200)

    def test_normal_use_is_never_slowed(self):
        """A burst far beyond a busy person: opening pages, sharing, uploading, deleting."""
        for _ in range(5):
            self.assertEqual(self.request("GET", "/")[0], 200)
            for asset in ("style.css", "app.js", "background.js", "logo.svg"):
                self.assertEqual(self.request("GET", "/static/" + asset)[0], 200)
        for i in range(25):
            self.assertEqual(self.request("POST", "/clip", f"cmd {i}".encode())[0], 200)
        for i in range(150):  # a folder of 150 files dropped at once
            self.assertEqual(self.upload(f"f{i}.txt", b"x")[0], 200)
        self.assertEqual(self.request("GET", "/f/missing.txt")[0], 404)
        self.assertEqual(self.shield.banned, {})

    def test_streams_per_address(self):
        self.shield.max_streams = 1
        live, _ = self.open_stream()
        with live:
            status, body, _ = self.request("GET", "/events")
            self.assertEqual(status, 200)
            self.assertIn(f"retry: {STREAM_RETRY_MS}\nevent: once\n".encode(), body)

    def test_connections_per_address(self):
        self.shield.max_connections = 2
        idle = [socket.create_connection(self.server.server_address, timeout=5) for _ in range(2)]
        try:
            self.wait_for(lambda: self.shield.open.get(("127.0.0.1", "connection")) == 2)
            with self.assertRaises(OSError):
                self.request("GET", "/api")
        finally:
            for sock in idle:
                sock.close()
        self.wait_for(lambda: ("127.0.0.1", "connection") not in self.shield.open)
        self.assertEqual(self.request("GET", "/api")[0], 200)

    def test_stale_entries_are_pruned(self):
        self.shield.take("10.0.0.1", "request")
        self.shield.strike("10.0.0.1")
        self.shield.banned["10.0.0.2"] = time.time() - 1
        for key in self.shield.buckets:
            self.shield.buckets[key][1] -= 601
        self.shield.strikes["10.0.0.1"] = [(time.time() - 61, 1)]
        self.shield.prune()
        self.assertEqual((self.shield.buckets, self.shield.strikes, self.shield.banned), ({}, {}, {}))


if __name__ == "__main__":
    unittest.main()
