"""Per-address limits set far above what a person does.

They slow down floods and scanners without anyone noticing, and an address that
piles up refused requests is blocked for a while. Everything stays in memory.
"""

import ipaddress
import threading
import time

RATES = {                     # bucket: (burst, refill per second)
    "request": (300, 10),     # every request; opening the page makes about 15
    "write": (60, 1),         # commands, deletions, clear and undo
    "upload": (300, 5),       # files; a whole folder dropped at once stays under the burst
    "check": (10, 1 / 6),     # browser checks started or submitted
    "login": (10, 1 / 20),    # passwords tried, trips to the sign-in provider and back
}
STRIKE_STATUSES = {400, 403, 404, 405, 414, 501}
THROTTLE_WEIGHT = 0.1         # a 429 counts this much: the UI waits them out, a flood does not
STRIKE_LIMIT = 30             # refused requests within STRIKE_WINDOW seconds...
STRIKE_WINDOW = 60
BAN_SECONDS = 900             # ...block the address for this long
MAX_STREAMS_PER_IP = 10
MAX_CONNECTIONS_PER_IP = 40
EXEMPT = (ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128"))


def strike_weight(status):
    """How much a reply with this status counts towards a block."""
    return 1 if status in STRIKE_STATUSES else THROTTLE_WEIGHT if status == 429 else 0


class Shield:
    """Limits are attributes, so one server (or one test) can tune its own."""

    def __init__(self):
        self.rates = dict(RATES)
        self.strike_limit = STRIKE_LIMIT
        self.max_streams = MAX_STREAMS_PER_IP
        self.max_connections = MAX_CONNECTIONS_PER_IP
        self.exempt = list(EXEMPT)
        self.lock = threading.Lock()
        self.buckets = {}     # (address, bucket) -> [tokens, updated]
        self.strikes = {}     # address -> [(time, weight)] of refused requests
        self.banned = {}      # address -> blocked until
        self.open = {}        # (address, "connection" | "stream") -> count

    def covers(self, ip):
        """False for exempt addresses (loopback), which are never limited."""
        return not any(ip in net for net in self.exempt)

    def take(self, address, bucket):
        """Spend one token; returns 0, or the seconds to wait when the bucket is empty."""
        burst, rate = self.rates[bucket]
        now = time.time()
        with self.lock:
            tokens, updated = self.buckets.get((address, bucket), (burst, now))
            tokens = min(burst, tokens + (now - updated) * rate)
            if tokens < 1:
                self.buckets[(address, bucket)] = [tokens, now]
                return max(1, round((1 - tokens) / rate))
            self.buckets[(address, bucket)] = [tokens - 1, now]
            return 0

    def strike(self, address, weight=1):
        """Count a refused request; True when it gets the address blocked."""
        now = time.time()
        with self.lock:
            recent = [s for s in self.strikes.get(address, []) if now - s[0] < STRIKE_WINDOW] + [(now, weight)]
            if sum(w for _, w in recent) >= self.strike_limit - 1e-9 and address not in self.banned:
                self.banned[address] = now + BAN_SECONDS
                self.strikes.pop(address, None)
                return True
            self.strikes[address] = recent
            return False

    def ban_left(self, address):
        """Seconds until the address is unblocked, 0 when it is not blocked."""
        with self.lock:
            left = self.banned.get(address, 0) - time.time()
            if left <= 0:
                self.banned.pop(address, None)
                return 0
            return int(left) + 1

    def acquire(self, address, kind, limit):
        with self.lock:
            count = self.open.get((address, kind), 0)
            if count >= limit:
                return False
            self.open[(address, kind)] = count + 1
            return True

    def release(self, address, kind):
        with self.lock:
            count = self.open.get((address, kind), 0) - 1
            if count > 0:
                self.open[(address, kind)] = count
            else:
                self.open.pop((address, kind), None)

    def prune(self):
        now = time.time()
        with self.lock:
            for key, (_, updated) in list(self.buckets.items()):
                if now - updated > 600:
                    del self.buckets[key]
            for address, recent in list(self.strikes.items()):
                if now - recent[-1][0] > STRIKE_WINDOW:
                    del self.strikes[address]
            for address, until in list(self.banned.items()):
                if until < now:
                    del self.banned[address]
