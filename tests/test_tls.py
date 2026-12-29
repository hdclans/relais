"""HTTPS with TEAMPASTE_TLS_CERT / TEAMPASTE_TLS_KEY."""

import contextlib
import json
import re
import shutil
import socket
import ssl
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from helpers import TEST_BITS, quiet, solve

from teampaste.check import BrowserCheck
from teampaste.config import Config, ConfigError
from teampaste.server import Server, tls_context

TLS = Path(__file__).resolve().parent / "tls"
CERT, KEY = str(TLS / "cert.pem"), str(TLS / "key.pem")


class TlsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = Path(tempfile.mkdtemp(prefix="teampaste-tls-"))
        cls.server = quiet(Server(Config(data=cls.data, tls_cert=CERT, tls_key=KEY), ("127.0.0.1", 0)))
        cls.server.check = BrowserCheck.load(cls.data, bits=TEST_BITS)
        cls.base = cls.server.url
        cls.client = ssl.create_default_context(cafile=CERT)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.data, ignore_errors=True)

    def request(self, method, path, body=None, headers=None):
        req = urllib.request.Request(self.base + path, data=body, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=5, context=self.client) as res:
                return res.status, res.read(), res.headers
        except urllib.error.HTTPError as err:
            with err:
                return err.code, err.read(), err.headers

    def test_https_and_secure_pass(self):
        self.assertTrue(self.base.startswith("https://"))
        status, body, _ = self.request("GET", "/")
        self.assertEqual(status, 200)
        challenge = re.search(rb'data-challenge="([^"]+)"', body).group(1).decode()
        proof = json.dumps({"challenge": challenge, "nonce": solve(challenge)}).encode()
        status, _, headers = self.request("POST", "/verify", proof)
        self.assertEqual(status, 200)
        self.assertIn("; Secure", headers["Set-Cookie"])
        cookie = {"Cookie": headers["Set-Cookie"].split(";")[0]}
        self.assertEqual(self.request("POST", "/clip", b"over tls", cookie)[0], 200)
        self.assertEqual(self.request("GET", "/raw", headers=cookie)[1], b"over tls")

    def test_plain_http_and_silent_clients_do_not_block(self):
        with socket.create_connection(self.server.server_address, timeout=5) as plain:
            plain.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
            with contextlib.suppress(ConnectionResetError):  # no clear-text answer, connection dropped
                self.assertNotIn(b"HTTP/1", plain.recv(1024))
        with socket.create_connection(self.server.server_address, timeout=5):
            # A client that never starts the handshake holds only its own thread.
            self.assertEqual(self.request("GET", "/static/style.css")[0], 200)

    def test_old_protocols_refused(self):
        client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        client.load_verify_locations(CERT)
        try:
            client.maximum_version = ssl.TLSVersion.TLSv1_1
        except (ValueError, ssl.SSLError):
            self.skipTest("TLS 1.1 is not available in this OpenSSL")
        with socket.create_connection(self.server.server_address, timeout=5) as raw, \
                self.assertRaises((ssl.SSLError, OSError)):
            client.wrap_socket(raw, server_hostname="127.0.0.1").do_handshake()

    def test_bad_certificate_paths(self):
        with self.assertRaises((OSError, ssl.SSLError)):
            tls_context(str(TLS / "missing.pem"))
        with self.assertRaises((OSError, ssl.SSLError)):
            tls_context(CERT)  # key not in the certificate file
        with self.assertRaisesRegex(ConfigError, "TEAMPASTE_TLS_CERT"):
            Server(Config(data=self.data, tls_cert=str(TLS / "missing.pem")), ("127.0.0.1", 0))


if __name__ == "__main__":
    unittest.main()
