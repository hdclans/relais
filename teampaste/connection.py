"""One connection: TLS handshake, timeouts, log, replies, and reading the request.

The bottom layer of the handler: Connection, then Access (teampaste.access), Login (teampaste.login) and
Handler (teampaste.handler), each knowing only the ones before it. Shared state is reached through the
server: config, store, check, shield, languages, sessions, provider.
"""

import contextlib
import functools
import html
import ipaddress
import re
import ssl
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler

from .assets import assets
from .i18n import COOKIE
from .shield import BAN_SECONDS, strike_weight

CHUNK = 256 * 1024
DRAIN_LIMIT = 16 * 1024 * 1024  # refused bodies up to this size are read so the client gets the reply
SOCKET_TIMEOUT = 60             # seconds of client silence before a connection is dropped
HEADER_TIMEOUT = 10             # the same while the request line and headers come in, so idle connections go quickly
HANDSHAKE_TIMEOUT = 10          # seconds a client gets to finish the TLS handshake

PAGE_HEADERS = (
    ("Content-Security-Policy",
     "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
     "object-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"),
    ("Cross-Origin-Opener-Policy", "same-origin"),
)


def client_ip(address):
    """The client address, with IPv4-mapped IPv6 addresses reduced to IPv4."""
    ip = ipaddress.ip_address(address)
    return getattr(ip, "ipv4_mapped", None) or ip


def printable(text):
    """One line whatever the text: a name chosen elsewhere cannot forge another line of the log."""
    return "".join(c if c.isprintable() else "?" for c in text)


def minutes(seconds):
    return f"{-(-seconds // 60)} min"


class Connection(BaseHTTPRequestHandler):
    """One request per connection (HTTP/1.0, the http.server default): an idle connection never
    holds one of the server's slots, and every reply ends by closing it."""

    headers = {}               # until the request is read
    timeout = HEADER_TIMEOUT   # until the headers are in (parse_request), then SOCKET_TIMEOUT
    user = ""                  # account named in the log, once a layer above knows it

    def setup(self):
        super().setup()
        # Shared state, bound once per connection: a shield or store swapped meanwhile is released correctly.
        self.store, self.check, self.shield = self.server.store, self.server.check, self.server.shield
        self.config, self.sessions, self.provider = self.server.config, self.server.sessions, self.server.provider
        self.secure = isinstance(self.connection, ssl.SSLSocket)
        self.handshake_failed = self.secure and not self.handshake()
        self.ip = client_ip(self.client_address[0])
        self.address = str(self.ip)
        self.shielded = self.shield.covers(self.ip)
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

    @functools.cached_property
    def texts(self):
        """The texts in the language of this request."""
        return self.server.languages.pick(self.cookie(COOKIE), self.headers.get("Accept-Language") or "")

    def t(self, key, **values):
        return self.texts(key, **values)

    def size(self, n):
        return self.texts.size(n)

    # -- log ------------------------------------------------------------------

    def log(self, action):
        """One line per action with the client address and account, never contents (journalctl -u teampaste)."""
        print(printable(" ".join(filter(None, (self.client_address[0], self.user, action)))), flush=True)

    def log_message(self, *args):
        pass

    def log_error(self, fmt, *args):
        """Without what http.server quotes of a malformed request line: it could hold a sign-in code."""
        self.log((fmt % args).partition(" (")[0])

    # -- replies --------------------------------------------------------------

    def send_response(self, *args, **kwargs):
        self.replied = True
        super().send_response(*args, **kwargs)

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
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")  # no other site may embed a reply

    def version_string(self):
        """The Server header: no version, neither ours nor Python's, for a scanner to look up."""
        return "TeamPaste"

    def send_page(self, name, values, status=HTTPStatus.OK, headers=()):
        """An HTML page from web/, its {{placeholders}} filled in with `values`, escaped, and with {{lang}},
        {{other}} and {{language}}: its language, then the code and name of the one it offers, if any.
        All at once, so a value that looks like a placeholder stays as it is."""
        other = self.server.languages.other(self.texts)
        values = {"lang": self.texts.lang, "other": other.lang if other else "",
                  "language": other("language") if other else "", **values}
        page = re.sub(r"\{\{(\w+)\}\}", lambda found: html.escape(values[found[1]]),
                      assets()[f"web/{name}"].decode())
        self.send(page, "text/html; charset=utf-8", status, headers=[*PAGE_HEADERS, *headers])

    def fail(self, status, message, headers=()):
        """Refuse with a line of text. A refusal that replies otherwise calls strike() itself."""
        self.strike(status)
        self.send(message + "\n", status=status, headers=headers)

    def send_error(self, code, message=None, explain=None):
        """Malformed requests and unknown methods count as refusals too."""
        self.strike(code)
        super().send_error(code, message, explain)

    def strike(self, status):
        """Count a refusal towards a block of this address."""
        weight = strike_weight(status)
        if self.shielded and weight and self.shield.strike(self.address, weight):
            self.log(f"blocked for {minutes(BAN_SECONDS)} after too many refused requests")

    def set_cookie(self, name, value, max_age, path="/", secure=None):
        """The header that sets a cookie, or drops it with a `max_age` of 0. Secure, unless told otherwise,
        over HTTPS or when TEAMPASTE_URL says that a proxy serves it, so the browser never sends it in clear."""
        if secure is None:
            secure = self.secure or (self.config.url or "").startswith("https:")
        return "Set-Cookie", (f"{name}={value}; Path={path}; Max-Age={max_age}; HttpOnly; SameSite=Lax"
                              + ("; Secure" if secure else ""))

    # -- request parsing ------------------------------------------------------

    def route(self):
        # http.server decodes the request line as latin-1; restore UTF-8 for accented names.
        raw = self.path.encode("latin-1").decode("utf-8", "replace")
        url = urllib.parse.urlparse(raw)
        return urllib.parse.unquote(url.path), urllib.parse.parse_qs(url.query)

    def cookie(self, name):
        """A cookie of the request, "" when absent. http.cookies would fail on the odd ones that other
        services of the same host may have set."""
        pairs = (pair.partition("=") for pair in (self.headers.get("Cookie") or "").split(";"))
        return {key.strip(): value.strip() for key, _, value in pairs}.get(name, "")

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

    def read_body(self, limit):
        length = self.content_length()
        if length is None:
            return None
        if length > limit:
            self.refuse_body(length, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, self.t("too_large", max=self.size(limit)))
            return None
        return self.rfile.read(length)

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
