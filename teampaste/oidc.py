"""Signing in with an OpenID Connect provider: Microsoft Entra ID, Google, Keycloak, Authentik, Okta...

Authorization code flow with PKCE (S256) and a client secret. The ID token is read straight from the
token endpoint, over a TLS connection whose certificate is verified: OpenID Connect Core 3.1.3.7 (6)
accepts that in place of the signature. A token that comes any other way is never read.

Messages of the exceptions may be logged: they never hold a code, a token or a secret.
"""

import base64
import hashlib
import http.client
import ipaddress
import json
import re
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

SCOPES = "openid profile email"
REQUEST_TIMEOUT = 10        # seconds for one request to the provider
MAX_ANSWER = 1024 * 1024    # bytes read from one answer
DISCOVERY_TTL = 3600        # seconds the provider's endpoints are remembered
LOGIN_TTL = 600             # seconds to sign in at the provider
MAX_LOGINS = 10_000         # sign-ins under way, the oldest leaves first
CLOCK_DRIFT = 120           # seconds the provider's clock may differ from ours
MAX_USER = 100              # characters of the account shown and logged
GOOGLE_HOST = "accounts.google.com"
GMAIL = ("@gmail.com", "@googlemail.com")
ENTRA_HOSTS = ("login.microsoftonline.com", "login.microsoftonline.us", "login.partner.microsoftonline.cn")


class ProviderDown(Exception):
    """The provider is unreachable, or its answer is not OpenID Connect."""


class LoginRefused(Exception):
    """This sign-in is not accepted. `user` is set when the account is known but not allowed."""

    def __init__(self, message, user=None):
        super().__init__(message)
        self.user = user


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the code and the secret to an address nobody checked."""

    def redirect_request(self, *args):
        return None


def is_loopback(host):
    try:
        return host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def is_safe(url):
    """An https address, or http on this machine, that fits in a header and takes a query."""
    if not (isinstance(url, str) and url.isascii() and url.isprintable()) or " " in url or "#" in url:
        return False
    try:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname
    except ValueError:
        return False
    return bool(host) and (parts.scheme == "https" or (parts.scheme == "http" and is_loopback(host)))


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def single(params, name):
    """The value of a parameter given exactly once, else None."""
    values = params.get(name, [])
    return values[0] if len(values) == 1 else None


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def strings(value):
    """The strings of a claim that holds one or a list of them."""
    values = value if isinstance(value, list) else [value]
    return [item for item in values if isinstance(item, str)]


def shown_name(value):
    """A claim as shown and logged: one short line, or "" when it is not text."""
    return "".join(c for c in value if c.isprintable()).strip()[:MAX_USER] if isinstance(value, str) else ""


def error_code(value):
    """An OAuth error code fit for the log; it may come from the address bar, so nothing else passes."""
    return value if value and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value) else "unnamed error"


def read_claims(token):
    """The claims of an ID token (header.claims.signature), without looking at the signature."""
    try:
        _, payload, _ = token.split(".")
        claims = json.loads(base64.b64decode(payload + "=" * (-len(payload) % 4), altchars=b"-_", validate=True))
    except (AttributeError, ValueError, RecursionError):
        claims = None
    if not isinstance(claims, dict):
        raise ProviderDown("no readable ID token in the provider's answer")
    return claims


class Provider:
    def __init__(self, issuer, client_id, client_secret, redirect_uri, allow=frozenset(), groups=frozenset()):
        self.issuer = issuer
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.allow = allow            # lower-case addresses ("ana@corp.fr") and domains ("@corp.fr")
        self.groups = groups          # exact values of the `groups` and `roles` claims
        self.host = urllib.parse.urlsplit(issuer).hostname or ""
        self.entra = self.host in ENTRA_HOSTS
        self.google = self.host == GOOGLE_HOST
        self.brand = "microsoft" if self.entra else "google" if self.google else "other"  # web/static/providers/
        self.label = self.host if self.brand == "other" else self.brand.capitalize()
        self.timeout = REQUEST_TIMEOUT
        self.max_answer = MAX_ANSWER
        self.discovery_ttl = DISCOVERY_TTL
        self.login_ttl = LOGIN_TTL
        self.max_logins = MAX_LOGINS
        self.clock_drift = CLOCK_DRIFT
        self.tls = ssl.create_default_context()  # system store, or SSL_CERT_FILE
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_2
        self.lock = threading.Lock()  # never held during a request to the provider
        self.logins = {}              # state -> (time, nonce, PKCE verifier), oldest first
        self.discovered = None        # (time, discovery document)

    def start(self):
        """(state, address to send the browser to) of a new sign-in."""
        endpoint = self.discover()["authorization_endpoint"]
        state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        with self.lock:
            while len(self.logins) >= self.max_logins:
                del self.logins[next(iter(self.logins))]
            self.logins[state] = time.monotonic(), nonce, verifier
        query = urllib.parse.urlencode({
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": SCOPES,
            "state": state,
            "nonce": nonce,
            "code_challenge": b64url(hashlib.sha256(verifier.encode()).digest()),
            "code_challenge_method": "S256",
        })
        return state, f"{endpoint}{'&' if '?' in endpoint else '?'}{query}"

    def finish(self, params, browser_state):
        """The account signed in by the callback `params` (as parse_qs gives them)."""
        nonce, verifier = self.take_login(single(params, "state"), browser_state)
        if "iss" in params and single(params, "iss") != self.issuer:  # RFC 9207
            raise LoginRefused("answer from another provider")
        if "error" in params:
            raise LoginRefused(f"the provider refused: {error_code(single(params, 'error'))}")
        code = single(params, "code")
        if not code:
            raise LoginRefused("no code in the provider's answer")
        claims = read_claims(self.redeem(code, verifier).get("id_token"))
        self.check_claims(claims, nonce)
        return self.admit(claims)

    def prune(self):
        now = time.monotonic()
        with self.lock:
            for state, (started, _, _) in list(self.logins.items()):
                if now - started >= self.login_ttl:
                    del self.logins[state]

    def take_login(self, state, browser_state):
        """Nonce and verifier of a pending sign-in, which works once. The browser is checked before the
        state is used up: whoever only saw the address of a callback cannot spoil the sign-in of its owner."""
        if not state or state != browser_state:
            raise LoginRefused("sign-in started in another browser")
        with self.lock:
            started, nonce, verifier = self.logins.pop(state, (None, None, None))
        if started is None or time.monotonic() - started >= self.login_ttl:
            raise LoginRefused("sign-in unknown, already used or too old")
        return nonce, verifier

    def discover(self):
        """The provider's discovery document, checked, kept for an hour. Failures are not kept."""
        with self.lock:
            if self.discovered and time.monotonic() - self.discovered[0] < self.discovery_ttl:
                return self.discovered[1]
        status, found = self.request(self.issuer.rstrip("/") + "/.well-known/openid-configuration")
        if status != 200:
            raise ProviderDown(f"discovery answered {status}")
        if found.get("issuer") != self.issuer:
            raise ProviderDown("discovery names another issuer than TEAMPASTE_OIDC_ISSUER")
        for name in ("authorization_endpoint", "token_endpoint"):
            if not is_safe(found.get(name)):
                raise ProviderDown(f"discovery gives no https {name}")
        with self.lock:
            self.discovered = time.monotonic(), found
        return found

    def redeem(self, code, verifier):
        """The token endpoint's answer for a code."""
        found = self.discover()
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": self.redirect_uri,
                "code_verifier": verifier}
        headers = {}
        methods = found.get("token_endpoint_auth_methods_supported")
        if isinstance(methods, list) and "client_secret_basic" not in methods:
            form.update(client_id=self.client_id, client_secret=self.client_secret)
        else:  # RFC 6749 2.3.1: form-urlencoded first, so a ":" cannot shift the limit between the two
            pair = f"{urllib.parse.quote_plus(self.client_id)}:{urllib.parse.quote_plus(self.client_secret)}"
            headers["Authorization"] = "Basic " + base64.b64encode(pair.encode()).decode()
        status, answer = self.request(found["token_endpoint"], form, headers)
        if 400 <= status < 500 and isinstance(answer.get("error"), str):
            raise LoginRefused(f"the provider refused the code: {error_code(answer['error'])}")
        if status != 200:
            raise ProviderDown(f"the token endpoint answered {status}")
        return answer

    def request(self, url, form=None, headers=None):
        """(status, JSON object) of one request to the provider: a POST with a form, else a GET."""
        if not is_safe(url):
            raise ProviderDown("the provider's address is not https")
        handlers = [NoRedirect, urllib.request.HTTPSHandler(context=self.tls)]
        if is_loopback(urllib.parse.urlsplit(url).hostname):
            handlers.append(urllib.request.ProxyHandler({}))  # plain http never leaves this machine
        req = urllib.request.Request(  # noqa: S310 - is_safe() checked the scheme
            url, data=urllib.parse.urlencode(form).encode() if form else None,
            headers={"Accept": "application/json", "User-Agent": "TeamPaste", **(headers or {})})
        deadline = time.monotonic() + self.timeout
        try:
            try:
                res = urllib.request.build_opener(*handlers).open(req, timeout=self.timeout)
            except urllib.error.HTTPError as err:  # any status but 2xx, redirects included
                res = err
            with res:
                status, body = res.code, self.read(res, deadline)
        except (OSError, http.client.HTTPException, ValueError) as err:
            raise ProviderDown(f"request failed: {getattr(err, 'reason', None) or type(err).__name__}") from None
        try:
            answer = json.loads(body)
        except (ValueError, RecursionError):
            answer = None
        if not isinstance(answer, dict):
            raise ProviderDown(f"answer {status} without a JSON object")
        return status, answer

    def read(self, res, deadline):
        """A whole body, within the size and the time allowed: the socket timeout alone restarts at each byte."""
        body = b""
        while True:
            piece = res.read1(65536)
            if not piece:
                return body
            body += piece
            if len(body) > self.max_answer:
                raise ProviderDown("answer too large")
            if time.monotonic() > deadline:
                raise ProviderDown("answer too slow")

    def check_claims(self, claims, nonce):
        """The token is from our provider, for us, for this sign-in, and current."""
        if claims.get("iss") != self.issuer:
            raise ProviderDown("ID token from another issuer")
        audience = claims.get("aud")
        several = isinstance(audience, list) and len(audience) > 1
        if self.client_id not in strings(audience) or (several and claims.get("azp") != self.client_id):
            raise LoginRefused("ID token meant for another application")
        if claims.get("nonce") != nonce:
            raise LoginRefused("ID token of another sign-in")
        now, expires, issued = time.time(), claims.get("exp"), claims.get("iat")
        if not (is_number(expires) and is_number(issued)
                and now - self.clock_drift < expires and issued <= now + self.clock_drift):
            raise LoginRefused("ID token expired or not valid yet: check the clocks")
        if not shown_name(claims.get("sub")):
            raise LoginRefused("ID token without an account")

    def address(self, claims):
        """The address that opens access, or "". An email the provider did not verify may be made up; Entra ID
        does not say, but its administrators set preferred_username. Google only vouches for Gmail and Workspace
        accounts (`hd`): a personal account opened with a company address outlives the job."""
        if self.entra:
            address = claims.get("preferred_username")
        else:
            verified = claims.get("email_verified")  # some providers send it as a string
            address = claims.get("email") if verified is True or verified == "true" else None
        if not isinstance(address, str):
            return ""
        if self.google and not address.lower().endswith(GMAIL) and not shown_name(claims.get("hd")):
            return ""
        return address

    def admit(self, claims):
        """The user to show and log, once allowed in."""
        address = self.address(claims)
        names = [address] + [claims.get(name) for name in ("preferred_username", "email", "name", "sub")]
        user = next(filter(None, map(shown_name, names)))
        if not (self.allow or self.groups) or self.allows(address) or self.groups.intersection(
                strings(claims.get("groups")) + strings(claims.get("roles"))):
            return user
        if self.groups and "groups" not in claims and "_claim_names" in claims:
            raise LoginRefused("account in too many groups for Entra ID to list them", user)
        raise LoginRefused("account not allowed", user)

    def allows(self, address):
        # Lower-casing maps a few look-alikes to ASCII (the Kelvin sign to "k"): only ASCII goes through it.
        address = address.lower() if address.isascii() else address
        name, _, domain = address.rpartition("@")
        return bool(name) and (address in self.allow or "@" + domain in self.allow)
