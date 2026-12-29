"""Signing in (docs/specs/authentication.md): the session a browser needs, and the /auth/ routes."""

import urllib.parse
from http import HTTPStatus

from .access import Access, is_public
from .auth import password_matches
from .config import MAX_PASSWORD
from .oidc import LOGIN_TTL, LoginRefused, ProviderDown


class Login(Access):
    session = None     # token of the session that let this request in; `user` is its account, "" with a password

    def gate(self, path, page=False):
        """The checks below, then a session, unless the mode, the route or a script's token needs none."""
        if not super().gate(path, page):
            return False
        if self.config.auth == "none" or self.by_token or is_public(path):
            return True
        if self.find_session():  # looked up on the /auth/ routes too: signing out needs to know which one
            return True
        if path in self.AUTH_PATHS:
            return True
        if page:
            self.welcome()
        else:
            self.refuse_session()
        return False

    # -- session --------------------------------------------------------------

    def find_session(self):
        """True when the cookie opens a session, which then names the request (`session`, `user`)."""
        token = self.cookie("teampaste_session")
        user = self.sessions.find(token)
        if user is None:
            return False
        self.session, self.user = token, user
        return True

    def session_over(self):
        """True once the session that let this request in has ended. A script with the token has none."""
        return self.session is not None and self.sessions.find(self.session) is None

    def refuse_session(self):
        length = self.content_length()
        if length is not None:
            self.refuse_body(length, HTTPStatus.UNAUTHORIZED, self.t("login_required"))

    def open_session(self, user=""):
        """Always a new token, and the session it replaces ends. Returns the header of its cookie."""
        self.sessions.revoke(self.cookie("teampaste_session"))
        token = self.sessions.create(user)
        self.user = user
        self.log("signed in")
        return self.set_cookie("teampaste_session", token, max(1, int(self.sessions.ttl)))

    def sign_out(self, query):
        """POST /auth/logout; a session that is already over is no error."""
        if self.read_body(MAX_PASSWORD) is None:
            return
        if self.session is not None:
            self.sessions.revoke(self.session)
            self.store.notify()  # wakes the live pages of this session, which end at once
            self.log("signed out")
        self.send("ok", headers=[self.set_cookie("teampaste_session", "", 0)])

    # -- sign-in page ---------------------------------------------------------

    def welcome(self):
        """GET / without a session: the sign-in page. The provider only sends back to TEAMPASTE_URL, so a browser
        that came by another address goes there first."""
        if self.config.auth == "oidc" and not self.at_home():
            self.send(status=HTTPStatus.FOUND, headers=[("Location", self.config.url + "/")])
        else:
            self.send_login_page()

    def at_home(self):
        """True when the browser came by TEAMPASTE_URL, "https://host" and "host:443" being the same."""
        home = urllib.parse.urlsplit(self.config.url)
        default = 443 if home.scheme == "https" else 80
        try:
            here = urllib.parse.urlsplit("//" + (self.headers.get("Host") or home.netloc).strip())
            return ((here.hostname or "").rstrip("."), here.port or default) == (
                home.hostname.rstrip("."), home.port or default)
        except ValueError:
            return False

    def send_login_page(self, error="", status=HTTPStatus.OK, headers=()):
        self.strike(status)
        brand, button = "", ""
        if self.provider:
            brand, button = self.provider.brand, self.t("login_with", provider=self.provider.label)
        self.send_page("login.html", {
            "mode": self.config.auth, "password": self.t("login_password"), "show": self.t("login_show"),
            "submit": self.t("login_submit"), "brand": brand, "with": button, "error": error,
            "unreachable": self.t("login_unreachable")}, status, headers)

    # -- password -------------------------------------------------------------

    def sign_in(self, query):
        """POST /auth/password"""
        given = self.read_body(MAX_PASSWORD)
        if given is None:
            return
        if not password_matches(self.config, given):
            self.log("refused: wrong password")
            self.fail(HTTPStatus.FORBIDDEN, self.t("login_wrong"))
            return
        self.send("ok", headers=[self.open_session()])

    # -- provider -------------------------------------------------------------

    def leave_for_provider(self, query):
        """GET /auth/login"""
        if not self.limit("login"):
            return
        try:
            state, address = self.provider.start()
        except ProviderDown as err:
            self.provider_down(err)
            return
        self.send(status=HTTPStatus.FOUND, headers=[
            ("Location", address), self.set_cookie("teampaste_login", state, LOGIN_TTL, "/auth")])

    def back_from_provider(self, query):
        """GET /auth/callback"""
        if not self.limit("login"):
            return
        forget = self.set_cookie("teampaste_login", "", 0, "/auth")
        try:
            user = self.provider.finish(query, self.cookie("teampaste_login"))
        except ProviderDown as err:
            self.provider_down(err, forget)
        except LoginRefused as err:
            self.user = err.user or ""
            self.log(f"refused: {err}")
            reason = self.t("login_denied", user=err.user) if err.user else self.t("login_failed")
            self.send_login_page(reason, HTTPStatus.FORBIDDEN, [forget])
        else:
            self.send(status=HTTPStatus.SEE_OTHER, headers=[("Location", "/"), self.open_session(user), forget])

    def provider_down(self, err, *headers):
        self.log(f"sign-in provider: {err}")
        self.send_login_page(self.t("login_down", provider=self.provider.label), HTTPStatus.BAD_GATEWAY, headers)

    # -- routes ---------------------------------------------------------------

    AUTH_ROUTES = {  # (method, path, TEAMPASTE_AUTH) -> what answers
        ("POST", "/auth/password", "password"): sign_in,
        ("GET", "/auth/login", "oidc"): leave_for_provider,
        ("GET", "/auth/callback", "oidc"): back_from_provider,
        ("POST", "/auth/logout", "password"): sign_out,
        ("POST", "/auth/logout", "oidc"): sign_out,
    }
    AUTH_PATHS = frozenset(path for _, path, _ in AUTH_ROUTES)  # reached without a session

    def auth_route(self, path, query):
        """Answer a sign-in route; False when it is not one of this mode."""
        answer = self.AUTH_ROUTES.get((self.command, path, self.config.auth))
        if answer is None:
            return False
        answer(self, query)
        return True
