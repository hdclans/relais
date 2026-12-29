"""Shared test setup: a real TeamPaste server on a free port with its own data directory."""

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = 0o600 if os.name == "posix" else 0o666  # Windows has no such mode: the folder decides who reads
sys.path.insert(0, str(ROOT))

from teampaste.check import BrowserCheck  # noqa: E402
from teampaste.config import MB, Config  # noqa: E402
from teampaste.handler import Handler  # noqa: E402
from teampaste.server import Server  # noqa: E402
from teampaste.shield import Shield  # noqa: E402

CERT, KEY = (str(ROOT / "tests" / "tls" / name) for name in ("cert.pem", "key.pem"))
TEST_BITS = 8  # an easy browser check, solved instantly by the tests


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


opener = urllib.request.build_opener(NoRedirect)


def quiet(server):
    """Tests do not print the one-line-per-action log."""
    server.RequestHandlerClass = type("QuietHandler", (server.RequestHandlerClass,), {"log": lambda self, a: None})
    return server


def proof_ok(challenge, nonce):
    bits = int(challenge.split(".")[2])
    digest = hashlib.sha256(f"{challenge}:{nonce}".encode()).digest()
    return int.from_bytes(digest[:4], "big") >> (32 - bits) == 0


def solve(challenge):
    return str(next(n for n in range(10 ** 7) if proof_ok(challenge, n)))


class ServerTestCase(unittest.TestCase):
    """One server per test class, 1 MB per file and 2 MB in all; state reset before each test."""

    settings = {}  # more Config fields, such as a sign-in mode

    @classmethod
    def setUpClass(cls):
        cls.data = Path(tempfile.mkdtemp(prefix="teampaste-test-"))
        cls.config = Config(data=cls.data, max_upload=MB, max_storage=2 * MB, ttl=3600, **cls.settings)
        cls.server = quiet(Server(cls.config, ("127.0.0.1", 0)))
        cls.store = cls.server.store
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.data, ignore_errors=True)

    def setUp(self):
        self.server.config = self.config
        self.server.shield = Shield()
        self.server.check = BrowserCheck.load(self.data, bits=TEST_BITS)
        self.browser_pass = self.cookie = "teampaste_pass=" + self.server.check.new_pass()
        if self.server.sessions is not None:
            self.cookie += "; teampaste_session=" + self.server.sessions.create()
        self.request("POST", "/clear")
        for entry in self.store.deleted.iterdir():
            entry.unlink()
        self.store.bin.clear()
        self.store.notify()  # tests edit the store directly: drop the shared state built before

    def request(self, method, path, body=None, headers=None, browser=True):
        """`browser`: send the cookie a browser holds after passing the check."""
        headers = {"Cookie": self.cookie, **(headers or {})} if browser else headers or {}
        req = urllib.request.Request(self.base + path, data=body, method=method, headers=headers)
        try:
            with opener.open(req, timeout=5) as res:
                return res.status, res.read(), res.headers
        except urllib.error.HTTPError as err:
            with err:
                return err.code, err.read(), err.headers

    def state(self):
        return json.loads(self.request("GET", "/api")[1])

    def upload(self, name, data):
        return self.request("POST", "/up?name=" + urllib.parse.quote(name), data)

    def raw_request(self, lines):
        """Open a connection and send a hand-written request; returns the socket."""
        sock = socket.create_connection(self.server.server_address, timeout=5)
        sock.sendall(lines)
        return sock

    def open_stream(self):
        """A live page: a connection to /events that has received the state once."""
        sock = self.raw_request(f"GET /events HTTP/1.1\r\nHost: 127.0.0.1\r\nCookie: {self.cookie}\r\n\r\n".encode())
        received = b""
        while b"data: " not in received:
            piece = sock.recv(65536)
            self.assertTrue(piece, received)  # closed without the state
            received += piece
        return sock, received

    @contextlib.contextmanager
    def log_lines(self):
        """The log as written, without the silence of `quiet`: the lines are there once the block ends."""
        silent, out, lines = self.server.RequestHandlerClass, io.StringIO(), []
        self.server.RequestHandlerClass = Handler
        try:
            with contextlib.redirect_stdout(out):
                yield lines
        finally:
            self.server.RequestHandlerClass = silent
            lines += out.getvalue().splitlines()

    def check_page_challenge(self):
        status, body, _ = self.request("GET", "/", browser=False)
        self.assertEqual(status, 200)
        self.assertIn(b"/static/verify.js", body)
        return re.search(rb'data-challenge="([^"]+)"', body).group(1).decode()

    def verify(self, challenge, nonce):
        body = json.dumps({"challenge": challenge, "nonce": nonce}).encode()
        return self.request("POST", "/verify", body, browser=False)

    def wait_for(self, condition):
        deadline = time.time() + 5
        while not condition():
            self.assertLess(time.time(), deadline, "timed out")
            time.sleep(0.01)


class Shielded:
    """Mixin: the loopback address is treated like any other client, so the shield applies.
    Rerunning a whole suite with it proves normal use never trips the shield."""

    def setUp(self):
        super().setUp()
        self.server.shield.exempt = []
