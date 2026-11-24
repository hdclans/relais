"""One-time browser check.

A stateless challenge "time.random.bits.signature": the browser (web/static/verify.js)
finds a nonce such that sha256("<challenge>:<nonce>") starts with `bits` zero bits,
and receives a signed pass "time.signature" valid for PASS_TTL, renewed silently
once it is older than PASS_RENEW. Scripts that do not run the page never get one.
"""

import hashlib
import hmac
import os
import secrets
import threading
import time

POW_BITS = 16             # leading zero bits (~1 s in a browser); verify.js has its own SHA-256
POW_EXTRA_BITS = 2        # added when checks pour in, up to ~4 s per check
POW_BUSY = 30             # checks started in a minute that add one bit
CHALLENGE_TTL = 300       # seconds to solve a check
PASS_TTL = 30 * 86400     # seconds a passed check is remembered without a visit
PASS_RENEW = 86400        # a pass older than this is renewed silently on the next visit
SECRET_BYTES = 32         # signing key length


def load_secret(path):
    """Signing key, kept in the data directory so passes survive restarts. A missing, empty or
    truncated key is replaced: an empty key would let anyone sign a pass."""
    try:
        secret = bytes.fromhex(path.read_text().strip())
        if len(secret) == SECRET_BYTES:
            return secret
    except (FileNotFoundError, ValueError):
        pass
    secret = secrets.token_bytes(SECRET_BYTES)
    tmp = path.with_suffix(".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(secret.hex())
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(path)
    return secret


class BrowserCheck:
    def __init__(self, secret, bits=POW_BITS):
        self.secret = secret
        self.bits = bits          # minimum difficulty
        self.busy = POW_BUSY
        self.lock = threading.Lock()
        self.used = {}            # solved challenge -> time, so each one works once
        self.started = []         # times checks were handed out, last minute

    @classmethod
    def load(cls, data, **options):
        return cls(load_secret(data / "secret"), **options)

    def sign(self, text):
        return hmac.new(self.secret, text.encode(), hashlib.sha256).hexdigest()

    def difficulty(self):
        """Bits for a new check: higher while checks pour in."""
        now = time.time()
        with self.lock:
            self.started = [t for t in self.started if now - t < 60] + [now]
            return self.bits + min(POW_EXTRA_BITS, (len(self.started) - 1) // self.busy)

    def new_challenge(self, bits):
        data = f"{int(time.time())}.{secrets.token_hex(8)}.{bits}"
        return f"{data}.{self.sign('challenge:' + data)}"

    def solved(self, challenge, nonce):
        """True once per valid, fresh, correctly signed and solved challenge."""
        try:
            issued, rand, bits, signature = challenge.split(".")
            age = time.time() - int(issued)
            bits = int(bits)
        except ValueError:
            return False
        data = f"{issued}.{rand}.{bits}"
        if not (hmac.compare_digest(signature, self.sign("challenge:" + data)) and 0 <= age <= CHALLENGE_TTL
                and self.bits <= bits <= 32):
            return False
        digest = hashlib.sha256(f"{challenge}:{nonce}".encode()).digest()
        if int.from_bytes(digest[:4], "big") >> (32 - bits):
            return False
        with self.lock:
            if challenge in self.used:
                return False
            self.used[challenge] = time.time()
        return True

    def new_pass(self):
        issued = str(int(time.time()))
        return f"{issued}.{self.sign('pass:' + issued)}"

    def cookie(self, secure=False):
        """Over HTTPS the pass is marked Secure, so the browser never sends it in clear."""
        return (f"relais_pass={self.new_pass()}; Path=/; Max-Age={PASS_TTL}; HttpOnly; SameSite=Lax"
                + ("; Secure" if secure else ""))

    def pass_age(self, value):
        """Seconds since a valid pass was issued, or None for a forged or expired one."""
        issued, _, signature = value.partition(".")
        if not (issued.isdigit() and hmac.compare_digest(signature, self.sign("pass:" + issued))):
            return None
        age = time.time() - int(issued)
        return age if 0 <= age < PASS_TTL else None

    def prune(self):
        now = time.time()
        with self.lock:
            for challenge, solved_at in list(self.used.items()):
                if now - solved_at > CHALLENGE_TTL:
                    del self.used[challenge]
