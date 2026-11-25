"""HTTP routes, access control and the shield hooks.

    GET  /                    web UI, or the one-time browser check
    GET  /static/<path>       UI assets
    GET  /api                 {"clips": [...], "files": [...], "bin": [...], "limits": {...}} (newest first)
    GET  /events              the same state as a Server-Sent Events stream
    GET  /raw                 latest command as plain text
    GET  /f/<name>            download a shared file
    POST /clip                share the request body as a command
    POST /up?name=<name>      upload the request body as a file; replies with the stored name
    POST /del?clip=<id>       move one command to the bin (10 minutes); replies with its bin id
    POST /del?file=<name>     move one file to the bin; replies with its bin id
    POST /clear               move every command and file to the bin
    POST /undo                restore the whole bin
    POST /undo?deleted=<id>   restore one bin entry; a non-empty body replaces the command's text
    POST /purge?deleted=<id>  delete one bin entry for good
    POST /verify              {"challenge", "nonce"}: pass the browser check, sets the pass cookie

Every route except /, /static and /verify needs the pass cookie (relais.check), or, for scripts,
"Authorization: Bearer <RELAIS_TOKEN>" when a token is set.
Every request goes through the shield (relais.shield) unless it comes from loopback.
The handler reaches shared state through its server: config, store, check, shield, texts.
"""

import contextlib
import hmac
import ipaddress
import json
import os
import shutil
import ssl
import urllib.parse
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler

from . import __version__
from .check import PASS_RENEW
from .config import WEB
from .shield import BAN_SECONDS, strike_weight
from .storage import MAX_CLIP, Gone, StorageFull

STATIC = (WEB / "static").resolve()
CHUNK = 256 * 1024
DRAIN_LIMIT = 16 * 1024 * 1024  # refused bodies up to this size are read so the client gets the reply
SOCKET_TIMEOUT = 60             # seconds of client silence before a connection is dropped
HEADER_TIMEOUT = 10             # the same while the request line and headers come in, so idle connections go quickly
HANDSHAKE_TIMEOUT = 10          # seconds a client gets to finish the TLS handshake
STREAM_RETRY_MS = 10000         # when streams are full, a page reloads the state this often

PAGE_POLICY = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
               "img-src 'self' data: blob:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}


def client_ip(address):
    """The client address, with IPv4-mapped IPv6 addresses reduced to IPv4."""
    ip = ipaddress.ip_address(address)
    return getattr(ip, "ipv4_mapped", None) or ip


def minutes(seconds):
    return f"{-(-seconds // 60)} min"


class Handler(BaseHTTPRequestHandler):
    """One request per connection (HTTP/1.0, the http.server default): an idle connection never
    holds one of the server's slots, and every reply ends by closing it."""

    server_version = f"Relais/{__version__}"
    timeout = HEADER_TIMEOUT   # until the headers are in (parse_request), then SOCKET_TIMEOUT

    def setup(self):
        super().setup()
        # Bound once per connection, so a shield or store swapped meanwhile is released correctly.
        self.store, self.check, self.shield = self.server.store, self.server.check, self.server.shield
        self.secure = isinstance(self.connection, ssl.SSLSocket)
        self.handshake_failed = self.secure and not self.handshake()
        self.ip = client_ip(self.client_address[0])
        self.address = str(self.ip)
        self.shielded = self.shield.covers(self.ip)
        self.renew_pass = False
        self.counted = self.shielded and self.shield.acquire(self.address, "connection", self.shield.max_connections)

    def handshake(self):
        """TLS handshake in this connection's thread, so a silent client blocks no one else."""
        self.connection.settimeout(HANDSHAKE_TIMEOUT)
        try:
            self.connection.do_handshake()
        except (ssl.SSLError, OSError):  # plain HTTP on the HTTPS port, scanners, timeouts
            return False
        self.connection.settimeout(self.timeout)
        return True

    def handle(self):
        if self.handshake_failed:
            return
        if self.shielded and not self.counted:
            return  # this address already holds its maximum of connections: just close
        super().handle()

    def finish(self):
        try:
            super().finish()
        except OSError:  # the client is gone or the handshake never completed
            pass
        finally:
            if self.counted:
                self.shield.release(self.address, "connection")

    def t(self, key, **values):
        return self.server.texts(key, **values)

    def size(self, n):
        return self.server.texts.size(n)

    def log_message(self, *args):
        pass

    def log_error(self, fmt, *args):
        self.log(fmt % args)

    def handle_one_request(self):
        """A safety net: an unexpected error answers 500 and logs one line instead of a traceback."""
        self.replied = False
        try:
            super().handle_one_request()
        except OSError:  # the client is gone
            pass
        except Exception as err:  # noqa: BLE001
            self.log(f"error: {type(err).__name__}: {err}")
            if not self.replied:
                with contextlib.suppress(OSError):
                    self.fail(HTTPStatus.INTERNAL_SERVER_ERROR, self.t("server_error"))

    def parse_request(self):
        """Headers are in: a body or a live stream may now take its time."""
        if not super().parse_request():
            return False
        self.connection.settimeout(SOCKET_TIMEOUT)
        return True

    def send_response(self, *args, **kwargs):
        self.replied = True
        super().send_response(*args, **kwargs)

    def log(self, action):
        """One line per action with the client address, never contents (journalctl -u relais)."""
        print(f"{self.client_address[0]} {action}", flush=True)

    # -- replies --------------------------------------------------------------

    def send(self, body=b"", ctype="text/plain; charset=utf-8", status=HTTPStatus.OK,
             cache="no-store", headers=()):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_common_headers()
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def send_common_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if self.renew_pass:
            self.send_header("Set-Cookie", self.check.cookie(self.secure))
            self.renew_pass = False

    def send_page(self, name, **values):
        """An HTML page from web/, with {{lang}} and the given {{placeholders}} filled in."""
        html = (WEB / name).read_text(encoding="utf-8")
        for key, value in {"lang": self.server.texts.lang, **values}.items():
            html = html.replace("{{" + key + "}}", value)
        self.send(html, CONTENT_TYPES[".html"], headers=[("Content-Security-Policy", PAGE_POLICY)])

    def fail(self, status, message, headers=()):
        """Every refusal goes through here (or send_error), so the shield counts it."""
        self.strike(status)
        self.send(message + "\n", status=status, headers=headers)

    def send_error(self, code, message=None, explain=None):
        """Malformed requests and unknown methods count as refusals too."""
        self.strike(code)
        super().send_error(code, message, explain)

    def strike(self, status):
        weight = strike_weight(status)
        if self.shielded and weight and self.shield.strike(self.address, weight):
            self.log(f"blocked for {minutes(BAN_SECONDS)} after too many refused requests")

    # -- request parsing ------------------------------------------------------

    def route(self):
        # http.server decodes the request line as latin-1; restore UTF-8 for accented names.
        raw = self.path.encode("latin-1").decode("utf-8", "replace")
        url = urllib.parse.urlparse(raw)
        return urllib.parse.unquote(url.path), urllib.parse.parse_qs(url.query)

    def content_length(self):
        """Declared body size, or None after replying 400 to a malformed header."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length >= 0:
                return length
        except ValueError:
            pass
        self.fail(HTTPStatus.BAD_REQUEST, self.t("bad_length"))
        return None

    def refuse_body(self, length, status, message, headers=()):
        """Refuse a request body. Small ones are read first: a client still sending when the
        connection closes sees a reset instead of the reply."""
        if length <= DRAIN_LIMIT:
            while length > 0:
                chunk = self.rfile.read(min(CHUNK, length))
                if not chunk:
                    break
                length -= len(chunk)
        self.fail(status, message, headers)

    def read_body(self, limit):
        length = self.content_length()
        if length is None:
            return None
        if length > limit:
            self.refuse_body(length, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, self.t("too_large", max=self.size(limit)))
            return None
        return self.rfile.read(length)

    # -- access control -------------------------------------------------------

    def limit(self, bucket):
        """Apply one rate limit; False after replying 429."""
        wait = self.shield.take(self.address, bucket) if self.shielded else 0
        if wait:
            self.fail(HTTPStatus.TOO_MANY_REQUESTS, self.t("too_many", wait=wait),
                      headers=[("Retry-After", str(wait))])
        return not wait

    def network_allowed(self):
        networks = self.server.config.allowed_networks
        return networks is None or any(self.ip in net for net in networks)

    def host_allowed(self):
        """Reject unknown host names, which is how DNS-rebinding pages reach a LAN service."""
        header = (self.headers.get("Host") or "").strip()
        if not header:
            return True
        host = header[1:header.find("]")] if header.startswith("[") else header.rsplit(":", 1)[0]
        try:
            ipaddress.ip_address(host)
            return True
        except ValueError:
            return host.lower().rstrip(".") in self.server.config.host_names

    def same_origin(self):
        """Browsers send Origin on cross-site POSTs; command-line clients send none."""
        origin = self.headers.get("Origin")
        return origin is None or urllib.parse.urlsplit(origin).netloc == self.headers.get("Host")

    def check_access(self):
        if not self.network_allowed():
            self.log("refused: network not allowed")
            self.fail(HTTPStatus.FORBIDDEN, self.t("network"))
            return False
        if not self.host_allowed():
            self.log(f"refused: unknown host name {self.headers.get('Host')!r}")
            self.fail(HTTPStatus.FORBIDDEN, self.t("host"))
            return False
        return True

    def pass_age(self):
        cookie = SimpleCookie(self.headers.get("Cookie") or "").get("relais_pass")
        return None if cookie is None else self.check.pass_age(cookie.value)

    def token_matches(self, header):
        """True for "Bearer <RELAIS_TOKEN>"; never when no token is set."""
        token = self.server.config.token
        scheme, _, value = header.strip().partition(" ")
        return bool(token) and scheme.lower() == "bearer" and hmac.compare_digest(
            value.strip().encode(), token.encode())

    def shield_allows(self):
        if not self.shielded:
            return True
        left = self.shield.ban_left(self.address)
        if left:
            self.send(self.t("blocked", left=minutes(left)) + "\n",
                      status=HTTPStatus.FORBIDDEN, headers=[("Retry-After", str(left))])
            return False
        return self.limit("request")

    def gate(self, path, page=False):
        """Run every access check; True when the request may proceed."""
        self.renew_pass = False
        if not self.shield_allows() or not self.check_access():
            return False
        if path.startswith("/static/") or path == "/verify":
            return True
        authorization = self.headers.get("Authorization")
        if authorization is not None:  # a script: the token replaces the browser check
            if self.token_matches(authorization):
                return True
            self.log("refused: wrong token")
            self.fail(HTTPStatus.FORBIDDEN, self.t("token_refused"))
            return False
        age = self.pass_age()
        if age is not None:
            self.renew_pass = age > PASS_RENEW
            return True
        if page:
            if not self.limit("check"):
                return False
            bits = self.check.difficulty()
            self.send_page("verify.html", challenge=self.check.new_challenge(bits), bits=str(bits),
                           status=self.t("verify_status"), failed=self.t("verify_failed"),
                           noscript=self.t("verify_noscript"))
        else:
            self.fail(HTTPStatus.FORBIDDEN, self.t("check_required"))
        return False

    # -- GET ------------------------------------------------------------------

    def do_GET(self):
        path, _ = self.route()
        if not self.gate(path, page=path == "/"):
            return
        if path == "/":
            self.send_page("index.html")
        elif path.startswith("/static/"):
            self.send_static(path[len("/static/"):])
        elif path == "/api":
            self.send(self.store.state_json(), "application/json; charset=utf-8")
        elif path == "/events":
            self.stream_events()
        elif path == "/raw":
            self.send(self.store.latest())
        elif path.startswith("/f/"):
            self.send_file(self.store.file_path(path[3:]))
        else:
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))

    def send_static(self, name):
        """Assets are revalidated on every load: an unchanged one costs a 304, not its bytes."""
        target = (STATIC / name).resolve()
        if not (target.is_relative_to(STATIC) and target.is_file()):
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))
            return
        st = target.stat()
        etag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.send_common_headers()
            self.end_headers()
            return
        ctype = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
        self.send(target.read_bytes(), ctype, cache="no-cache", headers=[("ETag", etag)])

    def send_file(self, target):
        try:
            f = target.open("rb")
        except (FileNotFoundError, IsADirectoryError):
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))
            return
        with f:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(os.fstat(f.fileno()).st_size))
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(target.name))
            self.send_header("Cache-Control", "no-store")
            self.send_common_headers()
            self.end_headers()
            shutil.copyfileobj(f, self.wfile, CHUNK)

    def stream_events(self):
        """Push the full state on every change, with a heartbeat to detect dead clients."""
        slot = self.server.streams
        if not slot.acquire(blocking=False):
            self.send_state_once()
            return
        if self.shielded and not self.shield.acquire(self.address, "stream", self.shield.max_streams):
            slot.release()
            self.send_state_once()
            return
        try:
            self.push_events()
        finally:
            slot.release()
            if self.shielded:
                self.shield.release(self.address, "stream")

    def send_state_once(self):
        """Too many live pages: send the state once and let the browser come back later,
        so the page keeps working (more slowly) and actions keep their connections. The "once"
        event tells the page that the end of this stream is expected, not a lost server."""
        self.send(f"retry: {STREAM_RETRY_MS}\nevent: once\ndata: {self.store.state_json()}\n\n",
                  "text/event-stream; charset=utf-8")

    def push_events(self):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_common_headers()
        self.end_headers()
        seen = None
        try:
            self.wfile.write(b"retry: 2000\n\n")
            while True:
                current = self.store.wait_for_change(seen, timeout=20)
                if current != seen:
                    seen = current
                    self.wfile.write(b"data: " + self.store.state_json().encode() + b"\n\n")
                else:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except OSError:
            pass

    # -- POST -----------------------------------------------------------------

    def do_POST(self):
        path, query = self.route()
        if not self.gate(path):
            return
        if not self.same_origin():
            self.log(f"refused: cross-site request from {self.headers.get('Origin')!r}")
            self.fail(HTTPStatus.FORBIDDEN, self.t("cross_site"))
            return
        bucket = {"/verify": "check", "/up": "upload"}.get(path, "write")
        wait = self.shield.take(self.address, bucket) if self.shielded else 0
        if wait:
            length = self.content_length()
            if length is not None:
                self.refuse_body(length, HTTPStatus.TOO_MANY_REQUESTS, self.t("too_many", wait=wait),
                                 headers=[("Retry-After", str(wait))])
            return
        if path == "/up":
            self.receive_file(query.get("name", ["file"])[0])
            return
        if path == "/verify":
            self.verify()
            return
        actions = {"/clip": self.add_clip, "/del": self.delete, "/clear": self.clear, "/undo": self.undo,
                   "/purge": self.purge}
        if path not in actions:
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))
            return
        body = self.read_body(MAX_CLIP)
        if body is None:
            return
        reply = actions[path](query, body)
        if isinstance(reply, tuple):
            self.fail(*reply)
        else:
            self.send(reply)

    # Actions reply with a text, or with (status, message) when they are refused.

    def add_clip(self, query, body):
        if not body.strip():
            return HTTPStatus.BAD_REQUEST, self.t("empty_clip")
        self.store.add_clip(body.decode("utf-8", "replace"))
        self.log(f"clip {self.size(len(body))}")
        return "ok"

    def delete(self, query, body):
        """?clip=<id> or ?file=<name>; replies with the undo id, empty when it was already gone."""
        if "clip" in query:
            self.log("delete clip")
            return self.store.delete_clip(query["clip"][0])
        if "file" in query:
            name = query["file"][0]
            self.log(f"delete file {self.store.file_path(name).name!r}")
            return self.store.delete_file(name)
        return HTTPStatus.BAD_REQUEST, self.t("bad_request")

    def clear(self, query, body):
        self.store.clear()
        self.log("clear")
        return "ok"

    def undo(self, query, body):
        """?deleted=<id> restores one entry, with the body as its new text when a command was
        edited; without an id the whole bin comes back."""
        if "deleted" not in query:
            try:
                restored = self.store.restore_all()
            except StorageFull:
                self.log("restore all: storage full")
                return HTTPStatus.INSUFFICIENT_STORAGE, self.t("storage_full_retry")
            self.log(f"restore all ({restored})")
            return "ok" if restored else self.t("nothing_to_restore")
        text = body.decode("utf-8", "replace") if body else None
        try:
            self.store.restore(query["deleted"][0], text)
        except Gone:
            self.log("restore: too late")
            return HTTPStatus.GONE, self.t("gone")
        except StorageFull:
            self.log("restore: storage full")
            return HTTPStatus.INSUFFICIENT_STORAGE, self.t("storage_full_retry")
        self.log("restore" + (" edited" if text is not None else ""))
        return "ok"

    def purge(self, query, body):
        """Delete one entry of the bin for good."""
        try:
            self.store.purge(query.get("deleted", [""])[0])
        except Gone:
            return HTTPStatus.GONE, self.t("gone")
        self.log("delete for good")
        return "ok"

    def verify(self):
        body = self.read_body(1024)
        if body is None:
            return
        try:
            proof = json.loads(body)
            solved = self.check.solved(str(proof["challenge"]), str(proof["nonce"]))
        except (ValueError, KeyError, TypeError):
            solved = False
        if not solved:
            self.log("refused: browser check failed")
            self.fail(HTTPStatus.FORBIDDEN, self.t("check_failed"))
            return
        self.log("browser check passed")
        self.send("ok", headers=[("Set-Cookie", self.check.cookie(self.secure))])

    def receive_file(self, name):
        """Stream an upload to disk, then publish it under a free name."""
        if self.headers.get("Content-Length") is None:
            self.fail(HTTPStatus.LENGTH_REQUIRED, self.t("length_required"))
            return
        length = self.content_length()
        if length is None:
            return
        store = self.store
        if length > store.max_upload:
            self.refuse_body(length, HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                             self.t("file_too_large", max=self.size(store.max_upload)))
            return
        try:
            store.reserve(length)
        except StorageFull as full:
            self.refuse_body(length, HTTPStatus.INSUFFICIENT_STORAGE,
                             self.t("storage_full", used=self.size(full.used), total=self.size(store.max_storage)))
            return
        tmp = store.incoming_path()
        target = None
        try:
            with tmp.open("wb") as out:
                remaining = length
                while remaining:
                    chunk = self.rfile.read(min(CHUNK, remaining))
                    if not chunk:
                        raise ConnectionError("upload interrupted")
                    out.write(chunk)
                    remaining -= len(chunk)
            target = store.publish(tmp, name, length)
        except (OSError, ConnectionError):  # client gone, disk full
            return
        finally:
            if target is None:  # whatever went wrong, nothing stays outside the quota
                tmp.unlink(missing_ok=True)
                store.release(length)
        self.log(f"upload {target.name!r} {self.size(length)}")
        self.send(target.name)
