"""The threaded HTTP server: connection limits and the shared state."""

import threading
import time
from http.server import ThreadingHTTPServer

from .check import BrowserCheck
from .handler import Handler
from .i18n import Texts
from .shield import Shield
from .storage import Store

MAX_CONNECTIONS = 200     # simultaneous connections, live UI streams included
MAX_STREAMS = 150         # live UI streams, so some connections always stay free for actions
MAINTENANCE_EVERY = 60    # seconds between expiry runs


class Server(ThreadingHTTPServer):
    """Refuses connections beyond MAX_CONNECTIONS.

    Holds what every request shares: config, store, browser check, shield and texts."""

    def __init__(self, config, address=None):
        self.config = config
        self.texts = Texts(config.lang)
        self.store = Store(config.data, max_upload=config.max_upload,
                           max_storage=config.max_storage, ttl=config.ttl)
        self.check = BrowserCheck.load(config.data)
        self.shield = Shield()
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self.streams = threading.BoundedSemaphore(MAX_STREAMS)
        super().__init__(address or (config.host, config.port), Handler)

    @property
    def url(self):
        host, port = self.server_address[:2]
        return f"http://{host}:{port}"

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
        """Expire old content and forget stale limits and solved checks."""
        self.store.expire()
        self.check.prune()
        self.shield.prune()

    def maintain_forever(self):
        while True:
            time.sleep(MAINTENANCE_EVERY)
            try:
                self.maintain()
            except OSError as err:
                print(f"expiry failed: {err}", flush=True)
