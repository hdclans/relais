"""A small OpenID Connect provider on loopback, for the tests only.

It signs `user` in without asking anything, but checks what a real provider checks at the token
endpoint: client authentication, redirect address, single use of the code, PKCE (S256).

    with FakeProvider() as idp:
        idp.claims = {"email": "bob@corp.fr", "groups": None}   # None removes a claim
        back = idp.approve(address)                             # the browser's part: callback address

For the browser tests: python3 tests/fake_idp.py --port 8795 --client-id teampaste --client-secret <s> \\
    --user ana@corp.fr
"""

import argparse
import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DISCOVERY = "/.well-known/openid-configuration"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def merged(base, changes):
    """`base` with `changes` on top; a change to None removes the entry."""
    return {name: value for name, value in {**base, **changes}.items() if value is not None}


class FakeProvider:
    def __init__(self, port=0, client_id="teampaste", client_secret="s3cret of the tests",  # noqa: S107 - a fake one
                 user="ana@corp.fr", host="127.0.0.1", tls=None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.user = user
        self.claims = {}            # overrides merged in the ID token
        self.discovery = {}         # overrides merged in the discovery document
        self.auth_methods = ["client_secret_basic", "client_secret_post"]  # accepted at the token endpoint
        self.error = None           # error code sent back instead of a code, such as "access_denied"
        self.send_iss = True        # RFC 9207: `iss` in the callback
        self.answers = {}           # path -> (status, body), sent as is; a list of bytes goes piece by piece
        self.delay = 0              # seconds before each piece of a body
        self.requests = []          # paths asked, in order
        self.codes = {}             # code -> the authorization request it answers
        self.lock = threading.Lock()
        self.thread = None
        self.server = ThreadingHTTPServer(("127.0.0.1", port), type("Bound", (FakeHandler,), {"idp": self}))
        self.server.daemon_threads = True
        self.server.block_on_close = False
        if tls:
            self.server.socket = tls.wrap_socket(self.server.socket, server_side=True)
        self.issuer = f"http{'s' if tls else ''}://{host}:{self.server.server_address[1]}"

    def start(self):
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        self.thread.start()
        return self

    def stop(self):
        if self.thread:
            self.server.shutdown()
            self.thread.join()
            self.thread = None
        self.server.server_close()

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    def approve(self, address):
        """What the browser does with the address TeamPaste gives: returns the callback address it is sent to."""
        opener = urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({}))
        try:
            with opener.open(address, timeout=5) as res:
                raise AssertionError(f"no redirect: {res.status}")
        except urllib.error.HTTPError as err:
            with err:
                if err.code != 302:
                    raise AssertionError(f"{err.code}: {err.read().decode()}") from None
                return err.headers["Location"]

    def configuration(self):
        return merged({
            "issuer": self.issuer,
            "authorization_endpoint": self.issuer + "/authorize",
            "token_endpoint": self.issuer + "/token",
            "jwks_uri": self.issuer + "/keys",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": self.auth_methods,
        }, self.discovery)

    def id_token(self, nonce):
        now = int(time.time())
        claims = merged({
            "iss": self.issuer, "aud": self.client_id, "sub": "subject-1", "iat": now, "exp": now + 300,
            "nonce": nonce, "email": self.user, "email_verified": True, "preferred_username": self.user,
            "name": self.user.partition("@")[0].title(), "groups": ["staff"],
        }, self.claims)
        parts = {"alg": "RS256", "typ": "JWT"}, claims
        return ".".join([b64url(json.dumps(part).encode()) for part in parts] + [b64url(b"not a real signature")])


class FakeHandler(BaseHTTPRequestHandler):
    idp = None

    def log_message(self, *args):
        pass

    def reply(self, status, body, **headers):
        pieces = body if isinstance(body, list) else [body if isinstance(body, bytes) else json.dumps(body).encode()]
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        try:
            for piece in pieces:
                time.sleep(self.idp.delay)
                self.wfile.write(piece)
        except OSError:
            pass  # the client gave up, as some tests want

    def route(self, routes):
        url = urllib.parse.urlsplit(self.path)
        self.idp.requests.append(url.path)
        if url.path in self.idp.answers:
            status, body = self.idp.answers[url.path]
            return self.reply(status, body, Location=self.idp.issuer + "/elsewhere")
        if url.path not in routes:
            return self.reply(404, {"error": "not_found"})
        return routes[url.path](url.query)

    def do_GET(self):
        self.route({DISCOVERY: lambda query: self.reply(200, self.idp.configuration()), "/authorize": self.authorize})

    def do_POST(self):
        self.form = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        self.route({"/token": self.token})

    def authorize(self, query):
        asked = dict(urllib.parse.parse_qsl(query))
        back = urllib.parse.urlsplit(asked.get("redirect_uri", ""))
        if not (asked.get("client_id") == self.idp.client_id and asked.get("response_type") == "code"
                and "openid" in asked.get("scope", "").split() and asked.get("code_challenge")
                and asked.get("code_challenge_method") == "S256" and back.scheme in ("http", "https")):
            return self.reply(400, {"error": "invalid_request"})
        answer = {"state": asked.get("state", "")}
        if self.idp.send_iss:
            answer["iss"] = self.idp.issuer
        if self.idp.error:
            answer["error"] = self.idp.error
        else:
            answer["code"] = secrets.token_urlsafe(24)
            with self.idp.lock:
                self.idp.codes[answer["code"]] = asked
        return self.reply(302, b"", Location=back._replace(query=urllib.parse.urlencode(answer)).geturl())

    def client(self, form):
        """The (method, id, secret) the client authenticates with."""
        scheme, _, value = self.headers.get("Authorization", "").partition(" ")
        if scheme != "Basic":
            return "client_secret_post", form.get("client_id"), form.get("client_secret")
        given_id, _, given_secret = base64.b64decode(value).decode().partition(":")
        return "client_secret_basic", urllib.parse.unquote_plus(given_id), urllib.parse.unquote_plus(given_secret)

    def token(self, query):
        form = dict(urllib.parse.parse_qsl(self.form))
        method, client_id, client_secret = self.client(form)
        if method not in self.idp.auth_methods or (client_id, client_secret) != (
                self.idp.client_id, self.idp.client_secret):
            return self.reply(401, {"error": "invalid_client"})
        with self.idp.lock:
            asked = self.idp.codes.pop(form.get("code"), None)  # gone at the first try, right or wrong
        challenge = b64url(hashlib.sha256(form.get("code_verifier", "").encode()).digest())
        if form.get("grant_type") != "authorization_code":
            return self.reply(400, {"error": "unsupported_grant_type"})
        if not asked or asked["redirect_uri"] != form.get("redirect_uri") or asked["code_challenge"] != challenge:
            return self.reply(400, {"error": "invalid_grant"})
        return self.reply(200, {"access_token": secrets.token_urlsafe(24), "token_type": "Bearer", "expires_in": 300,
                                "id_token": self.idp.id_token(asked.get("nonce"))})


def main():
    parser = argparse.ArgumentParser(description="Fake OpenID Connect provider, for the tests only.")
    parser.add_argument("--port", type=int, default=8795)
    parser.add_argument("--client-id", default="teampaste")
    parser.add_argument("--client-secret", required=True)
    parser.add_argument("--user", default="ana@corp.fr")
    options = parser.parse_args()
    idp = FakeProvider(options.port, options.client_id, options.client_secret, options.user, host="localhost")
    print(f"fake provider: {idp.issuer}", flush=True)
    try:
        idp.server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        idp.server.server_close()


if __name__ == "__main__":
    main()
