"""Who is signed in: the shared password and the sessions, whichever way they were opened.

The browser holds a random token in its relais_session cookie; data/sessions.json holds only the SHA-256
digest of each token, so a copy of the file opens nothing. The end of a session is fixed when it starts:
an account disabled at the provider is out within RELAIS_SESSION.
"""

import contextlib
import hashlib
import hmac
import json
import secrets
import threading
import time

from .check import load_secret
from .storage import write_private

MAX_SESSIONS = 5000          # the oldest leaves first
PASSWORD_ROUNDS = 600_000    # PBKDF2: about 0.2 s, once at start


def digest(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def password_bytes(config):
    """The password as set: bytes of the environment that are not UTF-8 come back as they were."""
    return (config.password or "").encode("utf-8", "surrogateescape")


def password_matches(config, given):
    """Constant time, whatever the length of the bytes given; never when no password is set."""
    expected, actual = (hashlib.sha256(value).digest() for value in (password_bytes(config), given))
    return hmac.compare_digest(expected, actual) and bool(config.password)


def fingerprint(config):
    """Changes with anything that decides who gets in, which signs everyone out. Salted by the key of this
    install and slow to compute for a password: a copy of sessions.json is no shortcut to guess it."""
    if config.auth == "password":
        salt = load_secret(config.data / "secret")
        decides = hashlib.pbkdf2_hmac("sha256", password_bytes(config), salt, PASSWORD_ROUNDS).hex()
    else:
        decides = [config.oidc_issuer, config.oidc_client_id, sorted(config.oidc_allow), sorted(config.oidc_groups)]
    return digest(json.dumps([config.auth, decides]))


class Sessions:
    def __init__(self, path, ttl, fingerprint):
        self.path = path
        self.ttl = ttl                      # seconds
        self.fingerprint = fingerprint
        self.max = MAX_SESSIONS
        self.lock = threading.Lock()
        self.sessions = {}                  # digest of the token -> (user, end), oldest first
        if path.exists():
            self.sessions = self.load()
            self.save()                     # what was not kept leaves the disk too: old settings may come back

    def load(self):
        """The sessions still valid, none when the file is damaged or from other settings. A RELAIS_SESSION
        made shorter since applies to them, a longer one does not."""
        now = time.time()
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            if saved["settings"] != self.fingerprint:
                return {}
            return {token: (str(user), min(float(end), now + self.ttl))
                    for token, (user, end) in saved["sessions"].items() if float(end) > now}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
            return {}

    def save(self):
        """Without a file that can be written, none is left: a session ended here must not come back."""
        try:
            write_private(self.path, json.dumps({"settings": self.fingerprint, "sessions": self.sessions}))
        except OSError as err:
            print(f"sessions not saved, a restart will sign everyone out: {err}", flush=True)
            with contextlib.suppress(OSError):
                self.path.unlink()

    def create(self, user=""):
        """Open a session; returns the token for the cookie."""
        token = secrets.token_urlsafe(32)
        with self.lock:
            while len(self.sessions) >= self.max:
                del self.sessions[next(iter(self.sessions))]
            self.sessions[digest(token)] = user, time.time() + self.ttl
            self.save()
        return token

    def find(self, token):
        """The user of a session ("" with the shared password), None when it is unknown or over."""
        with self.lock:
            user, end = self.sessions.get(digest(token), (None, 0))
        return user if time.time() < end else None

    def revoke(self, token):
        with self.lock:
            if self.sessions.pop(digest(token), None):
                self.save()

    def prune(self):
        now = time.time()
        with self.lock:
            left = {token: session for token, session in self.sessions.items() if now < session[1]}
            if len(left) < len(self.sessions):
                self.sessions = left
                self.save()
