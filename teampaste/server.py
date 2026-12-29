"""The threaded HTTP(S) server: connection limits, optional TLS and the shared state."""

import os
import ssl
import threading
import time
from http.server import ThreadingHTTPServer

from .auth import Sessions, fingerprint
from .check import BrowserCheck
from .config import ConfigError
from .handler import Handler
from .i18n import Languages
from .oidc import Provider
from .shield import Shield
from .storage import Store

MAX_CONNECTIONS = 500     # simultaneous connections, live UI streams included (a thread each)
MAX_STREAMS = 150         # live UI streams, so some connections always stay free for actions
MAINTENANCE_EVERY = 60    # seconds between expiry runs


def tls_context(cert, key=None):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key or None)
    return context


class Server(ThreadingHTTPServer):
    """Refuses connections beyond MAX_CONNECTIONS; serves HTTPS when the config has a certificate.

    Holds what every request shares: config, store, browser check, shield, languages, sessions (None in mode
    "none") and sign-in provider (None unless in mode "oidc")."""

    allow_reuse_address = os.name != "nt"  # on Windows it would let another program take the port over

    def __init__(self, config, address=None):
        self.config = config
        self.languages = Languages(config.lang)
        self.store = Store(config.data, max_upload=config.max_upload,
                           max_storage=config.max_storage, ttl=config.ttl)
        self.check = BrowserCheck.load(config.data)
        self.shield = Shield()
        self.sessions = self.provider = None
        sessions_file = config.data / "sessions.json"
        if config.auth == "none":
            sessions_file.unlink(missing_ok=True)  # a password that comes back does not bring them back
        else:
            self.sessions = Sessions(sessions_file, config.session, fingerprint(config))
        if config.auth == "oidc":
            self.provider = Provider(config.oidc_issuer, config.oidc_client_id, config.oidc_client_secret,
                                     config.url + "/auth/callback", config.oidc_allow, config.oidc_groups)
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self.streams = threading.BoundedSemaphore(MAX_STREAMS)
        self.tls = None
        if config.tls_cert or config.tls_key:
            try:
                self.tls = tls_context(config.tls_cert, config.tls_key)
            except (OSError, ssl.SSLError, TypeError) as err:
                raise ConfigError(
                    f"cannot load the TLS certificate (TEAMPASTE_TLS_CERT / TEAMPASTE_TLS_KEY): {err}") from None
        super().__init__(address or (config.host, config.port), Handler)

    @property
    def url(self):
        host, port = self.server_address[:2]
        return f"{'https' if self.tls else 'http'}://{host}:{port}"

    def get_request(self):
        sock, address = super().get_request()
        if self.tls is not None:
            # The handshake runs later in the connection's thread (Connection.handshake).
            sock = self.tls.wrap_socket(sock, server_side=True, do_handshake_on_connect=False)
        return sock, address

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def maintain(self):
        """Expire old content and forget stale limits, solved checks, ended sessions and abandoned sign-ins."""
        self.store.expire()
        self.check.prune()
        self.shield.prune()
        if self.sessions is not None:
            self.sessions.prune()
        if self.provider is not None:
            self.provider.prune()

    def maintain_forever(self):
        while True:
            time.sleep(MAINTENANCE_EVERY)
            try:
                self.maintain()
            except Exception as err:  # noqa: BLE001  (the thread must survive any error)
                print(f"expiry failed: {type(err).__name__}: {err}", flush=True)
