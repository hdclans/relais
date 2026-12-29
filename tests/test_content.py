"""Sharing commands and files, downloads, quotas and live updates."""

import contextlib
import dataclasses
import os
import re
import shutil
import socket
import tempfile
import threading
import time
import unittest
import urllib.parse
from pathlib import Path

from helpers import ROOT, ServerTestCase, quiet

from teampaste import handler
from teampaste import server as server_module
from teampaste.config import MB
from teampaste.handler import STREAM_RETRY_MS, Handler
from teampaste.server import Server
from teampaste.storage import MAX_CLIP


class ContentTest(ServerTestCase):
    def test_page_and_static(self):
        status, body, headers = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b'id="root"', body)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertNotIn("unsafe", headers["Content-Security-Policy"])
        self.assertEqual(headers["Server"], "TeamPaste")  # no version to look up
        status, _, headers = self.request("GET", "/static/style.css")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(self.request("GET", "/static/../pyproject.toml")[0], 404)
        self.assertEqual(self.request("GET", "/static/%2e%2e/pyproject.toml")[0], 404)
        self.assertEqual(self.request("GET", "/static/%2e%2e/%2e%2e/locales/fr.json")[0], 404)

    def test_scanners_know_every_route(self):
        documented = {(method, re.sub(r"<(\w+)>", r"{\1}", path.partition("?")[0])) for method, path in
                      re.findall(r"^    (GET|POST) +(/\S*)", handler.__doc__, re.M)}
        described, path = set(), None
        for line in (ROOT / "tests/security/openapi.yaml").read_text().partition("\npaths:\n")[2].splitlines():
            if found := re.match(r"  (/\S*):", line):
                path = found[1]
            described |= {(method.upper(), path) for method in re.findall(r"\b(get|post):", line)}
        self.assertEqual(described, documented - {("GET", "/events")})  # an endless reply stalls a scanner

    def test_clip_roundtrip(self):
        self.request("POST", "/clip", b"ipconfig /all")
        self.request("POST", "/clip", "Get-Disk | où".encode())
        self.assertEqual(self.request("GET", "/raw")[1].decode(), "Get-Disk | où")
        clips = self.state()["clips"]
        self.assertEqual([c["t"] for c in clips], ["Get-Disk | où", "ipconfig /all"])
        self.request("POST", "/del?clip=" + clips[0]["id"])
        self.assertEqual(self.request("GET", "/raw")[1], b"ipconfig /all")

    def test_clip_size_limit(self):
        status, _, _ = self.request("POST", "/clip", b"x" * (MAX_CLIP + 1))
        self.assertEqual(status, 413)

    def test_upload_download_and_duplicates(self):
        name = "rapport été.txt"
        self.assertEqual(self.upload(name, b"one")[:2], (200, name.encode()))
        status, stored, _ = self.upload(name, b"two")
        self.assertEqual(stored.decode(), "rapport été (2).txt")
        status, body, headers = self.request("GET", "/f/" + urllib.parse.quote(name))
        self.assertEqual((status, body), (200, b"one"))
        self.assertIn("UTF-8''", headers["Content-Disposition"])
        self.assertEqual({f["n"] for f in self.state()["files"]}, {name, "rapport été (2).txt"})
        self.request("POST", "/del?file=" + urllib.parse.quote(name))
        self.assertEqual(self.request("GET", "/f/" + urllib.parse.quote(name))[0], 404)

    def test_hostile_file_names(self):
        status, stored, _ = self.upload("a\x00b.txt", b"x")
        self.assertEqual((status, stored), (200, b"ab.txt"))
        status, stored, _ = self.upload("n" * 300 + ".txt", b"x")
        self.assertEqual(status, 200)
        self.assertTrue(stored.endswith(b".txt") and len(stored) <= 200)
        self.assertEqual(self.request("GET", "/f/a%00b.txt")[:2], (200, b"x"))
        self.assertEqual(self.request("GET", "/f/zz%00.txt")[0], 404)
        self.assertTrue(self.request("POST", "/del?file=a%00b.txt")[1].endswith(b"-ab.txt"))
        self.assertEqual(self.request("POST", "/del?file=zz%00.txt")[:2], (200, b""))
        self.assertEqual(list(self.store.incoming.iterdir()), [])

    def test_failed_upload_leaves_nothing_behind(self):
        publish = self.store.publish
        self.store.publish = lambda *args: (_ for _ in ()).throw(RuntimeError("boom"))
        try:
            self.assertEqual(self.upload("a.bin", b"x" * 1000)[0], 500)
        finally:
            self.store.publish = publish
        self.assertEqual(list(self.store.incoming.iterdir()), [])
        self.assertEqual(self.store.reserved, 0)
        self.assertEqual(self.upload("b.bin", b"x")[0], 200)

    def test_empty_command_and_incomplete_delete_are_refused(self):
        self.assertEqual(self.request("POST", "/clip", b"")[0], 400)
        self.assertEqual(self.request("POST", "/clip", b" \n\t")[0], 400)
        self.assertEqual(self.request("POST", "/del")[0], 400)
        self.assertEqual(self.state()["clips"], [])

    def test_maintenance_survives_any_error(self):
        calls = []

        def failing():
            calls.append(1)
            raise RuntimeError("boom")

        every, server_module.MAINTENANCE_EVERY = server_module.MAINTENANCE_EVERY, 0.01
        self.server.maintain = failing
        try:
            threading.Thread(target=self.server.maintain_forever, daemon=True).start()
            self.wait_for(lambda: len(calls) >= 2)
        finally:
            server_module.MAINTENANCE_EVERY = every
            del self.server.maintain

    def test_only_pictures_keep_their_type(self):
        """The page previews pictures; whatever could run stays plain bytes, and all are attachments."""
        for name, expected in (("capture.PNG", "image/png"), ("photo.jpeg", "image/jpeg"), ("logo.svg", None),
                               ("page.html", None), ("photo.png.html", None), ("sans-extension", None)):
            with self.subTest(name):
                self.request("POST", "/up?name=" + name, b"<script>1</script>")
                headers = self.request("GET", "/f/" + name)[2]
                self.assertEqual(headers["Content-Type"], expected or "application/octet-stream")
                self.assertTrue(headers["Content-Disposition"].startswith("attachment"))
                self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_upload_limits(self):
        self.assertEqual(self.upload("big.bin", b"x" * (MB + 1))[0], 413)
        self.assertEqual(self.upload("a.bin", b"x" * MB)[0], 200)
        self.assertEqual(self.upload("b.bin", b"x" * MB)[0], 200)
        self.assertEqual(self.upload("c.bin", b"x")[0], 507)
        self.assertEqual(list(self.store.incoming.iterdir()), [])

    def test_upload_needs_a_length(self):
        sock = self.raw_request(f"POST /up?name=x HTTP/1.1\r\nHost: 127.0.0.1\r\nCookie: {self.cookie}\r\n"
                                "Transfer-Encoding: chunked\r\n\r\n0\r\n\r\n".encode())
        with sock:
            self.assertIn(b" 411 ", sock.recv(65536))
        status, _, _ = self.request("POST", "/clip", b"x", headers={"Content-Length": "-1"})
        self.assertEqual(status, 400)

    def test_unsafe_file_names(self):
        _, stored, _ = self.upload("..\\..\\evil.txt", b"x")
        self.assertEqual(stored, b"evil.txt")
        self.assertTrue((self.store.files / "evil.txt").is_file())
        for name, expected in (("../../etc/passwd", b"passwd"), ("/tmp/x.sh", b"x.sh"), ("..", b"file"),
                               ("../" + self.data.name + "/clips.json", b"clips.json")):
            self.assertEqual(self.upload(name, b"x")[1], expected, name)
        stray = {p.name for p in self.data.rglob("*") if p.is_file() and p.parent != self.store.files}
        self.assertLessEqual(stray, {"clips.json", "deleted.json", "secret"})

    def test_downloads_stay_in_the_files_folder(self):
        (self.data / "outside.txt").write_text("private")
        try:
            for path in ("/f/../outside.txt", "/f/..%2foutside.txt", "/f/%2e%2e%2foutside.txt",
                         "/f/..%5coutside.txt", "/f/%2e%2e/secret", "/f/..", "/f/", "/f/incoming"):
                status, body, _ = self.request("GET", path)
                self.assertEqual(status, 404, path)
                self.assertNotIn(b"private", body)
        finally:
            (self.data / "outside.txt").unlink()

    def start_upload(self, name, size, first_bytes):
        """Open an upload of `size` bytes and send only its first bytes; returns the socket."""
        return self.raw_request((f"POST /up?name={name} HTTP/1.1\r\nHost: 127.0.0.1\r\nCookie: {self.cookie}\r\n"
                                 f"Content-Length: {size}\r\n\r\n").encode() + b"x" * first_bytes)

    def test_parallel_uploads_share_the_quota(self):
        self.assertEqual(self.upload("a.bin", b"x" * MB)[0], 200)
        sock = self.start_upload("b.bin", MB, 1000)
        with sock:
            self.wait_for(lambda: self.store.reserved == MB)
            self.assertEqual(self.state()["limits"]["free"], 0)
            # Without the reservation this second upload would fit too and overrun the quota.
            self.assertEqual(self.upload("c.bin", b"x" * MB)[0], 507)
            sock.sendall(b"x" * (MB - 1000))
            self.assertIn(b"200 OK", sock.recv(65536))
        self.assertEqual(self.store.reserved, 0)
        self.assertEqual(sorted(f["n"] for f in self.state()["files"]), ["a.bin", "b.bin"])

    def test_interrupted_upload_frees_its_reservation(self):
        sock = self.start_upload("cut.bin", MB, 1000)
        self.wait_for(lambda: self.store.reserved == MB)
        sock.close()
        self.wait_for(lambda: self.store.reserved == 0)
        self.wait_for(lambda: not list(self.store.incoming.iterdir()))
        self.assertEqual(self.upload("next.bin", b"x" * MB)[0], 200)

    def test_files_expire(self):
        self.request("POST", "/clip", b"old")
        self.upload("old.txt", b"o")
        self.store.clips[-1]["at"] -= 7200
        os.utime(self.store.files / "old.txt", (self.store.clips[-1]["at"],) * 2)
        self.request("POST", "/clip", b"new")
        self.store.expire()
        self.assertEqual([c["t"] for c in self.state()["clips"]], ["new"])
        self.assertEqual(self.state()["files"], [])

    def test_events_stream(self):
        sock, received = self.open_stream()
        with sock:
            self.assertIn(b"text/event-stream", received)
            self.request("POST", "/clip", b"live")
            received = b""
            while b"live" not in received:
                chunk = sock.recv(65536)
                self.assertTrue(chunk, "the stream ended early")
                received += chunk

    def test_state_is_built_once_per_change(self):
        first = self.store.state_json()
        self.assertIs(self.store.state_json(), first)
        self.request("POST", "/clip", b"next")
        self.assertIsNot(self.store.state_json(), first)
        self.assertIn('"next"', self.store.state_json())

    def test_static_files_are_revalidated(self):
        status, body, headers = self.request("GET", "/static/style.css")
        etag = headers["ETag"]
        self.assertTrue(body and etag)
        status, body, headers = self.request("GET", "/static/style.css", headers={"If-None-Match": etag})
        self.assertEqual((status, body, headers["ETag"]), (304, b"", etag))
        self.assertEqual(self.request("GET", "/static/style.css", headers={"If-None-Match": '"old"'})[0], 200)

    def test_idle_connections_are_dropped_quickly(self):
        """A connection that sends no request goes after HEADER_TIMEOUT; a slow body still gets SOCKET_TIMEOUT."""
        saved, Handler.timeout = Handler.timeout, 0.3
        try:
            idle = self.raw_request(b"")
            with idle:
                idle.settimeout(3)
                self.assertEqual(idle.recv(100), b"")
            slow = self.raw_request(f"POST /clip HTTP/1.1\r\nHost: 127.0.0.1\r\nCookie: {self.cookie}\r\n"
                                    "Content-Length: 4\r\n\r\n".encode())
            with slow:
                time.sleep(0.6)
                slow.sendall(b"slow")
                self.assertIn(b" 200 ", slow.recv(100))
        finally:
            Handler.timeout = saved
        self.assertEqual(self.state()["clips"][0]["t"], "slow")

    def test_connections_beyond_the_limit_are_closed(self):
        # A server of its own, limited to one connection from the start: on the shared one,
        # connections of earlier tests still finishing would free slots at any moment.
        data = Path(tempfile.mkdtemp(prefix="teampaste-slots-"))
        self.addCleanup(shutil.rmtree, data, True)
        server = quiet(Server(dataclasses.replace(self.config, data=data), ("127.0.0.1", 0)))
        server.slots = threading.BoundedSemaphore(1)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        holder = socket.create_connection(server.server_address, timeout=5)
        with holder:
            self.wait_for(lambda: not server.slots._value)
            extra = socket.create_connection(server.server_address, timeout=5)
            with extra:
                extra.sendall(b"GET /raw HTTP/1.1\r\n\r\n")
                with contextlib.suppress(ConnectionError):  # how Windows reports the same end
                    self.assertEqual(extra.recv(100), b"")

    def test_events_when_streams_are_full(self):
        saved = self.server.streams
        self.server.streams = threading.BoundedSemaphore(1)
        try:
            live, _ = self.open_stream()
            with live:
                # The next page still gets the state, then is told when to come back.
                status, body, headers = self.request("GET", "/events")
                self.assertEqual(status, 200)
                self.assertIn("text/event-stream", headers["Content-Type"])
                self.assertIn(f"retry: {STREAM_RETRY_MS}\nevent: once\n".encode(), body)
                self.assertIn(b'data: {"clips"', body)
                # Actions keep working while streams are full.
                self.assertEqual(self.request("POST", "/clip", b"busy")[0], 200)
        finally:
            self.server.streams = saved


if __name__ == "__main__":
    unittest.main()
