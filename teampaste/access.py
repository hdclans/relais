"""Who may use TeamPaste: shield, network, host name, origin, then the browser check or the scripts' token."""

import hmac
import ipaddress
import json
import urllib.parse
from http import HTTPStatus

from .check import PASS_RENEW, PASS_TTL
from .connection import Connection, minutes


def is_public(path):
    """Files and routes the check itself needs, open to every address allowed."""
    return path.startswith("/static/") or path == "/verify"


class Access(Connection):
    by_token = False     # let in by TEAMPASTE_TOKEN: a script, not a browser
    renew_pass = False   # the reply carries a new pass

    def gate(self, path, page=False):
        """Run every access check; True when the request may proceed."""
        if not self.shield_allows() or not self.check_access():
            return False
        if is_public(path):
            return True
        authorization = self.headers.get("Authorization")
        if authorization is not None:  # a script: the token replaces the browser check
            if self.token_matches(authorization):
                self.by_token = True
                return True
            self.log("refused: wrong token")
            self.fail(HTTPStatus.FORBIDDEN, self.t("token_refused"))
            return False
        age = self.pass_age()
        if age is not None:
            self.renew_pass = age > PASS_RENEW
            return True
        if page:
            self.send_check_page()
        else:
            self.fail(HTTPStatus.FORBIDDEN, self.t("check_required"))
        return False

    def accept_post(self, bucket):
        """What a POST needs on top of the gate: the same origin, and room in a rate limit."""
        if not self.same_origin():
            self.log(f"refused: cross-site request from {self.headers.get('Origin')!r}")
            self.fail(HTTPStatus.FORBIDDEN, self.t("cross_site"))
            return False
        return self.limit(bucket, drain=True)

    def limit(self, bucket, drain=False):
        """Apply one rate limit; False after replying 429. `drain` reads the body of the request first."""
        wait = self.shield.take(self.address, bucket) if self.shielded else 0
        if wait:
            length = self.content_length() if drain else 0
            if length is not None:
                self.refuse_body(length, HTTPStatus.TOO_MANY_REQUESTS, self.t("too_many", wait=wait),
                                 headers=[("Retry-After", str(wait))])
        return not wait

    def shield_allows(self):
        if not self.shielded:
            return True
        left = self.shield.ban_left(self.address)
        if left:
            self.send(self.t("blocked", left=minutes(left)) + "\n",
                      status=HTTPStatus.FORBIDDEN, headers=[("Retry-After", str(left))])
            return False
        return self.limit("request")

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

    def network_allowed(self):
        networks = self.config.allowed_networks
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
            return host.lower().rstrip(".") in self.config.host_names

    def same_origin(self):
        """Browsers send Origin on cross-site POSTs; command-line clients send none."""
        origin = self.headers.get("Origin")
        return origin is None or urllib.parse.urlsplit(origin).netloc == self.headers.get("Host")

    def token_matches(self, header):
        """True for "Bearer <TEAMPASTE_TOKEN>"; never when no token is set."""
        token = self.config.token
        scheme, _, value = header.strip().partition(" ")
        return bool(token) and scheme.lower() == "bearer" and hmac.compare_digest(
            value.strip().encode(), token.encode())

    # -- browser check --------------------------------------------------------

    def pass_age(self):
        return self.check.pass_age(self.cookie("teampaste_pass"))

    def pass_cookie(self):
        """Secure over HTTPS only: whoever opens another address than an https TEAMPASTE_URL must keep the pass
        to be sent there, or the check would start over for ever."""
        return self.set_cookie("teampaste_pass", self.check.new_pass(), PASS_TTL, secure=self.secure)

    def send_common_headers(self):
        super().send_common_headers()
        if self.renew_pass:
            self.send_header(*self.pass_cookie())
            self.renew_pass = False

    def send_check_page(self):
        if not self.limit("check"):
            return
        bits = self.check.difficulty()
        self.send_page("verify.html", {
            "challenge": self.check.new_challenge(bits), "bits": str(bits), "status": self.t("verify_status"),
            "failed": self.t("verify_failed"), "noscript": self.t("verify_noscript")})

    def verify(self):
        """POST /verify"""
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
        self.send("ok", headers=[self.pass_cookie()])
