"""Signing in with a browser: the password mode, the OpenID Connect mode and what a session opens."""

import contextlib
import dataclasses
import http.client
import re
import shutil
import socket
import ssl
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from fake_idp import DISCOVERY, FakeProvider
from helpers import CERT, KEY, ServerTestCase, quiet, solve

from teampaste import auth
from teampaste.config import MAX_PASSWORD, Config
from teampaste.server import Server

PASSWORD = "Réseau du 3e étage"  # noqa: S105  (test values)
TOKEN = "0123456789abcdef0123"  # noqa: S105
ROUTES = ("/api", "/raw", "/events", "/f/x", "/nope", "/auth/nope")  # GET, refused without a session


def cookies(headers):
    """name -> whole Set-Cookie header of a reply."""
    return {header.partition("=")[0]: header for header in headers.get_all("Set-Cookie", [])}


def value(header):
    return header.split(";")[0].partition("=")[2]


class SignInCase(ServerTestCase):
    """What the tests of both modes share. `cookie` holds the browser pass and a session, `browser_pass` no session."""

    def signed_out(self, method, path, body=None, headers=None, more=""):
        return self.request(method, path, body, {**(headers or {}), "Cookie": self.browser_pass + more}, browser=False)

    def assert_signed_in(self, token, user):
        self.assertEqual(self.server.sessions.find(token), user)
        status, body, _ = self.signed_out("GET", "/", more="; teampaste_session=" + token)
        self.assertEqual(status, 200)
        self.assertIn(f'data-auth="{self.config.auth}" data-user="{user}"'.encode(), body)


class CommonRules:
    """Mixin: rules of a session that hold in both modes."""

    def test_nothing_without_a_session(self):
        self.request("POST", "/clip", b"private")
        for path in ROUTES:
            status, body, _ = self.signed_out("GET", path)
            self.assertEqual((status, body.decode().strip()), (401,
                             self.server.languages.default("login_required")), path)
        for path in ("/clip", "/up?name=x.txt", "/del?file=x", "/clear", "/undo", "/purge?deleted=x", "/nope"):
            self.assertEqual(self.signed_out("POST", path, b"x")[0], 401, path)
        self.assertEqual([clip["t"] for clip in self.state()["clips"]], ["private"])
        self.assertEqual(self.signed_out("GET", "/static/login.js")[0], 200)

    def test_home_is_the_sign_in_page(self):
        status, body, headers = self.signed_out("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"/static/login.js", body)
        self.assertIn(f'data-mode="{self.config.auth}"'.encode(), body)
        self.assertNotIn(b"{{", body)
        self.assertNotIn(b"app.js", body)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertIn(b"app.js", self.request("GET", "/")[1])

    def test_browser_check_comes_first(self):
        session = {"Cookie": self.cookie.partition("; ")[2]}  # a session without the pass
        for path in (*ROUTES, "/auth/login", "/auth/callback"):
            self.assertEqual(self.request("GET", path, headers=session, browser=False)[0], 403, path)
        for path in ("/clear", "/auth/password", "/auth/logout"):
            self.assertEqual(self.request("POST", path, PASSWORD.encode(), session, browser=False)[0], 403, path)
        self.assertIn(b"/static/verify.js", self.request("GET", "/", headers=session, browser=False)[1])

    def test_bad_session_cookies(self):
        sessions = self.server.sessions
        ended, over = sessions.create(), sessions.create()
        sessions.revoke(ended)
        sessions.sessions[auth.digest(over)] = "", time.time() - 1
        for bad in ("", "x", ended, over, '"', '"\\777"', "é", next(iter(sessions.sessions))):
            self.assertEqual(self.signed_out("GET", "/api", more="; teampaste_session=" + bad)[0], 401, bad)

    def test_cookies_of_other_services_are_harmless(self):
        """Cookies ignore the port: whatever runs on the same host sends its own along."""
        for odd in ("a,b=1", "(x)[y]={1}", "novalue", ";;=;", "teampaste_session2=x"):
            sent = {"Cookie": f"{odd}; {self.cookie}; {odd}"}
            self.assertEqual(self.request("GET", "/api", headers=sent)[0], 200, odd)
        self.assertEqual(self.request("GET", "/api", headers={"Cookie": "teampaste_pass=1.é"}, browser=False)[0], 403)

    def test_failing_lookup_refuses(self):
        with mock.patch.object(self.server.sessions, "find", side_effect=RuntimeError("boom")):
            for path in ("/", "/api", "/events"):
                status, body, _ = self.request("GET", path)
                self.assertEqual((status, body.decode().strip()), (500, self.server.languages.default("server_error")))

    def test_scripts_keep_their_token(self):
        self.server.config = dataclasses.replace(self.config, token=TOKEN)
        bearer = {"Authorization": f"Bearer {TOKEN}"}
        self.assertEqual(self.request("POST", "/clip", b"uptime", bearer, browser=False)[0], 200)
        self.assertEqual(self.request("GET", "/raw", headers=bearer, browser=False)[1], b"uptime")
        self.assertEqual(self.request("GET", "/raw", headers={"Authorization": "Bearer x"})[0], 403)
        self.assertIn(b"event: once", self.once(bearer))
        with self.raw_request(f"GET /events HTTP/1.1\r\nAuthorization: Bearer {TOKEN}\r\n\r\n".encode()) as live:
            self.wait_for(lambda: b"uptime" in live.recv(65536))
            self.store.add_clip("still there")
            self.wait_for(lambda: b"still there" in live.recv(65536))

    def once(self, headers=None):
        """The reply of /events when no live page can be added."""
        with mock.patch.object(self.server, "streams", threading.BoundedSemaphore(1)) as slots:
            slots.acquire()
            return self.request("GET", "/events", headers=headers, browser=headers is None)[1]

    def test_sign_out(self):
        token = self.cookie.rpartition("=")[2]
        self.assertEqual(self.request("POST", "/auth/logout", b"", {"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/auth/logout")[0], 404)
        self.assertEqual(self.request("GET", "/api")[0], 200)
        status, body, headers = self.request("POST", "/auth/logout", b"")
        self.assertEqual((status, body), (200, b"ok"))
        self.assertEqual(cookies(headers)["teampaste_session"],
                         "teampaste_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")
        self.assertIsNone(self.server.sessions.find(token))
        self.assertEqual(self.request("GET", "/api")[0], 401)
        self.assertEqual(self.request("POST", "/auth/logout")[0], 200)  # again: nothing left to end
        self.assertEqual(self.request("POST", "/auth/logout", b"x" * (MAX_PASSWORD + 1))[0], 413)

    def test_signing_out_ends_the_live_pages_at_once(self):
        """All the tabs of the browser leave, without waiting for the heartbeat of 20 s."""
        (one, _), (two, _) = self.open_stream(), self.open_stream()
        with one, two:
            started = time.monotonic()
            self.request("POST", "/auth/logout")
            self.assertEqual((one.recv(65536), two.recv(65536)), (b"", b""))
            self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(self.signed_out("GET", "/events")[0], 401)

    def test_stream_sends_nothing_after_its_session(self):
        live, _ = self.open_stream()
        with live:
            self.server.sessions.revoke(self.cookie.rpartition("=")[2])
            self.store.add_clip("not for you")
            self.assertEqual(live.recv(65536), b"")

    def test_heartbeat_checks_the_session_too(self):
        wait = self.store.wait_for_change
        with mock.patch.object(self.store, "wait_for_change", lambda seen, timeout: wait(seen, 0.02)):
            live, _ = self.open_stream()
            with live:
                self.assertEqual(live.recv(8), b": ping\n\n")
                self.server.sessions.sessions[auth.digest(self.cookie.rpartition("=")[2])] = "", time.time()
                self.wait_for(lambda: live.recv(65536) == b"")  # pings on their way, then the end

    def test_state_sent_once_checks_the_session_too(self):
        self.store.add_clip("private")
        self.assertIn(b"private", self.once())
        build = self.store.state_json

        def signed_out_meanwhile():
            self.server.sessions.revoke(self.cookie.rpartition("=")[2])
            return build()

        with mock.patch.object(self.store, "state_json", signed_out_meanwhile):
            self.assertEqual(self.once().decode().strip(), self.server.languages.default("login_required"))

    def test_large_refused_upload_gets_its_reply(self):
        """The body is read first, or the page would see a lost connection and not the 401."""
        self.assertEqual(self.signed_out("POST", "/up?name=x.bin", b"x" * 3_000_000)[0], 401)
        with self.raw_request(f"POST /clip HTTP/1.1\r\nCookie: {self.browser_pass}\r\nContent-Length: x\r\n\r\n"
                              .encode()) as sock:
            self.assertIn(b" 400 ", sock.recv(65536).partition(b"\r\n")[0])

    def test_maintenance_prunes_sessions(self):
        self.server.sessions.sessions["old"] = "", time.time() - 1
        self.server.maintain()
        self.assertNotIn("old", self.server.sessions.sessions)

    def test_malformed_requests_leave_no_code_in_the_log(self):
        with self.log_lines() as lines:
            for line in ("GET /auth/callback?code=c0de&state=x y HTTP/1.1", "GET /auth/callback?code=x c0de",
                         "c0de /auth/callback?code=c0de HTTP/1.1"):
                with self.raw_request(f"{line}\r\nCookie: {self.browser_pass}\r\n\r\n".encode()) as sock:
                    self.assertIn(b"400" if "GET" in line else b"501", sock.recv(65536))
        self.assertEqual(len(lines), 3)
        self.assertNotIn("c0de", "".join(lines))


class PasswordTest(CommonRules, SignInCase):
    settings = {"auth": "password", "password": PASSWORD, "session": 7200.0}

    def sign_in(self, password=PASSWORD, more="", **headers):
        return self.signed_out("POST", "/auth/password", password.encode(), headers, more)

    def test_right_password(self):
        status, body, headers = self.sign_in(Origin=self.base)
        self.assertEqual((status, body), (200, b"ok"))
        cookie = cookies(headers)["teampaste_session"]
        self.assertTrue(cookie.endswith("; Path=/; Max-Age=7200; HttpOnly; SameSite=Lax"), cookie)
        self.assert_signed_in(value(cookie), "")

    def test_wrong_passwords(self):
        before = len(self.server.sessions.sessions)
        for wrong in ("", "wrong", PASSWORD + " ", PASSWORD.upper(), PASSWORD[:-1]):
            status, body, headers = self.sign_in(wrong)
            self.assertEqual((status, body.decode()), (403, "Mot de passe incorrect\n"))
            self.assertEqual(cookies(headers), {})
        self.assertEqual(self.signed_out("POST", "/auth/password", b"\xff\xfe")[0], 403)
        self.assertEqual(self.sign_in("x" * (MAX_PASSWORD + 1))[0], 413)
        self.assertEqual(len(self.server.sessions.sessions), before)

    def test_other_sites_cannot_sign_in(self):
        self.assertEqual(self.sign_in(Origin="http://evil.example")[0], 403)
        self.assertEqual(self.sign_in(Origin="null")[0], 403)

    def test_signing_in_again_replaces_the_session(self):
        first = value(cookies(self.sign_in()[2])["teampaste_session"])
        second = value(cookies(self.sign_in(more="; teampaste_session=" + first)[2])["teampaste_session"])
        self.assertIsNone(self.server.sessions.find(first))
        self.assert_signed_in(second, "")
        planted = value(cookies(self.sign_in(more="; teampaste_session=planted")[2])["teampaste_session"])
        self.assertNotEqual(planted, "planted")  # a token chosen by someone else is never taken over
        self.assertIsNone(self.server.sessions.find("planted"))

    def test_routes_of_the_other_mode(self):
        for cookie in (self.cookie, self.browser_pass):
            for path in ("/auth/login", "/auth/callback", "/auth/password"):
                self.assertEqual(self.request("GET", path, headers={"Cookie": cookie})[0], 404, path)
            self.assertEqual(self.request("POST", "/auth/login", b"", {"Cookie": cookie})[0], 404)

    def test_secure_cookies_over_https(self):
        data = Path(tempfile.mkdtemp(prefix="teampaste-login-"))
        self.addCleanup(shutil.rmtree, data, True)
        config = Config(data=data, auth="password", password=PASSWORD, tls_cert=CERT, tls_key=KEY)
        server = quiet(Server(config, ("127.0.0.1", 0)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        client = http.client.HTTPSConnection(*server.server_address, timeout=5,
                                             context=ssl.create_default_context(cafile=CERT))
        with contextlib.closing(client):
            client.request("POST", "/auth/password", PASSWORD.encode(),
                           {"Cookie": "teampaste_pass=" + server.check.new_pass()})
            reply = client.getresponse()
            self.assertEqual((reply.status, reply.read()), (200, b"ok"))
            self.assertTrue(cookies(reply.headers)["teampaste_session"].endswith("; Secure"))

    def test_renewed_pass_comes_with_the_session(self):
        """Two Set-Cookie headers in one reply."""
        check = self.server.check
        issued = str(int(time.time()) - 2 * 86400)
        self.browser_pass = f"teampaste_pass={issued}.{check.sign('pass:' + issued)}"
        found = cookies(self.sign_in()[2])
        self.assertEqual(sorted(found), ["teampaste_pass", "teampaste_session"])
        self.assertIsNotNone(check.pass_age(value(found["teampaste_pass"])))

    def test_log(self):
        with self.log_lines() as lines:
            token = value(cookies(self.sign_in()[2])["teampaste_session"])
            self.sign_in("wrong password")
            self.request("POST", "/clip", b"x" * 64)
            self.request("POST", "/auth/logout")
        self.assertEqual(lines, ["127.0.0.1 signed in", "127.0.0.1 refused: wrong password", "127.0.0.1 clip 64 o",
                                 "127.0.0.1 signed out"])
        self.assertNotIn(token, "".join(lines))


class OidcTest(CommonRules, SignInCase):
    @classmethod
    def setUpClass(cls):
        cls.idp = FakeProvider().start()
        cls.settings = {
            "auth": "oidc", "url": "http://127.0.0.1", "session": 7200.0, "oidc_issuer": cls.idp.issuer,
            "oidc_client_id": cls.idp.client_id, "oidc_client_secret": cls.idp.client_secret,
            "oidc_allow": frozenset({"@corp.fr"})}
        super().setUpClass()
        cls.config = dataclasses.replace(cls.config, url=cls.base)  # the port is known now
        cls.server.provider.redirect_uri = cls.base + "/auth/callback"

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.idp.stop()

    def setUp(self):
        super().setUp()
        self.idp.claims, self.idp.error, self.idp.answers = {}, None, {}
        self.server.provider.discovered = None

    def leave(self):
        """Up to the provider and back: (path of the callback, teampaste_login cookie of the browser)."""
        status, _, headers = self.signed_out("GET", "/auth/login")
        self.assertEqual(status, 302)
        back = self.idp.approve(headers["Location"])
        self.assertTrue(back.startswith(self.base + "/auth/callback?"))
        return back[len(self.base):], "; teampaste_login=" + value(cookies(headers)["teampaste_login"])

    def sign_in(self, more=""):
        path, login = self.leave()
        return self.signed_out("GET", path, more=login + more)

    def assert_refused(self, reply, status, text):
        """The sign-in page with the reason, and no trace of the attempt in the browser."""
        self.assertEqual(reply[0], status)
        self.assertIn(b"/static/login.js", reply[1])
        self.assertIn(f'role="alert">{text}</p>', reply[1].decode())
        self.assertNotIn("teampaste_session", cookies(reply[2]))
        self.assertIn("; Path=/auth; Max-Age=0;", cookies(reply[2])["teampaste_login"])

    def test_sign_in(self):
        _, _, headers = self.signed_out("GET", "/auth/login")
        self.assertTrue(headers["Location"].startswith(self.idp.issuer + "/authorize?"))
        login = cookies(headers)["teampaste_login"]
        self.assertTrue(login.endswith("; Path=/auth; Max-Age=600; HttpOnly; SameSite=Lax"))
        status, body, headers = self.sign_in()
        self.assertEqual((status, body, headers["Location"]), (303, b"", "/"))
        found = cookies(headers)
        self.assertTrue(found["teampaste_session"].endswith("; Path=/; Max-Age=7200; HttpOnly; SameSite=Lax"))
        self.assertIn("; Path=/auth; Max-Age=0;", found["teampaste_login"])
        self.assert_signed_in(value(found["teampaste_session"]), "ana@corp.fr")

    def test_signing_in_again_replaces_the_session(self):
        old = self.cookie.rpartition("=")[2]
        self.assertEqual(self.sign_in("; teampaste_session=" + old)[0], 303)
        self.assertIsNone(self.server.sessions.find(old))

    def test_account_not_allowed(self):
        self.idp.claims = {"email": "eve@other.example"}
        self.assert_refused(self.sign_in(), 403, "Le compte eve@other.example n&#x27;a pas accès à TeamPaste.")

    def test_account_name_cannot_write_in_the_page(self):
        name = '"><script>alert(1)</script>{{mode}}'
        self.idp.claims = {"email": None, "preferred_username": name}
        body = self.sign_in()[1].decode()
        self.assertNotIn("<script>alert", body)
        self.assertIn("&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;{{mode}}", body)
        token = self.server.sessions.create(name)
        body = self.signed_out("GET", "/", more="; teampaste_session=" + token)[1].decode()
        self.assertIn('data-user="&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;{{mode}}"', body)

    def test_callbacks_that_are_not_ours(self):
        failed = "La connexion n&#x27;a pas abouti. Réessayer."
        path, login = self.leave()
        self.assert_refused(self.signed_out("GET", path), 403, failed)  # started in another browser
        self.assert_refused(self.signed_out("GET", path, more="; teampaste_login=other"), 403, failed)
        self.assert_refused(self.signed_out("GET", "/auth/callback", more=login), 403, failed)
        self.assertEqual(self.signed_out("GET", path, more=login)[0], 303)
        self.assert_refused(self.signed_out("GET", path, more=login), 403, failed)  # works once

    def test_refused_by_the_provider(self):
        self.idp.error = "access_denied"
        self.assert_refused(self.sign_in(), 403, "La connexion n&#x27;a pas abouti. Réessayer.")

    def test_failed_callback_keeps_the_session(self):
        self.assertEqual(self.request("GET", "/auth/callback?state=forged")[0], 403)
        self.assertEqual(self.request("GET", "/api")[0], 200)

    def test_provider_down(self):
        down = "127.0.0.1 ne répond pas. Réessayer dans un instant."
        path, login = self.leave()
        self.idp.answers = {"/token": (500, {}), DISCOVERY: (503, {})}
        self.assert_refused(self.signed_out("GET", path, more=login), 502, down)
        self.server.provider.discovered = None
        status, body, headers = self.signed_out("GET", "/auth/login")
        self.assertEqual(status, 502)
        self.assertIn(down, body.decode())
        self.assertEqual(cookies(headers), {})
        self.assertEqual(self.request("GET", "/api")[0], 200)  # who is signed in keeps working

    def test_starts_without_the_provider(self):
        data = Path(tempfile.mkdtemp(prefix="teampaste-auth-"))
        self.addCleanup(shutil.rmtree, data, True)
        config = dataclasses.replace(self.config, data=data, oidc_issuer="http://127.0.0.1:9")
        server = Server(config, ("127.0.0.1", 0))
        server.server_close()
        self.assertEqual(server.provider.redirect_uri, self.base + "/auth/callback")

    def test_other_addresses_go_to_the_public_one(self):
        port = self.server.server_address[1]
        for host in ("localhost", f"localhost:{port}", "127.0.0.1", "127.0.0.1:1", "127.0.0.1:x", "[::1]:789"):
            status, _, headers = self.signed_out("GET", "/", headers={"Host": host})
            self.assertEqual((status, headers["Location"]), (302, self.base + "/"), host)
        self.assertEqual(self.request("GET", "/", headers={"Host": "localhost"})[0], 200)  # signed in: no need
        self.assertEqual(self.signed_out("GET", "/api", headers={"Host": "localhost"})[0], 401)
        with self.raw_request(f"GET / HTTP/1.0\r\nCookie: {self.browser_pass}\r\n\r\n".encode()) as sock:
            self.assertIn(b" 200 ", sock.recv(65536).partition(b"\r\n")[0])  # no Host at all

    def test_cookies_behind_an_https_proxy(self):
        """Those of the sign-in are Secure. The pass is not: a browser on another address, in clear, would lose it
        and start the check again and again instead of going to TEAMPASTE_URL."""
        path, login = self.leave()
        self.server.config = dataclasses.replace(self.config, url="https://teampaste.corp.fr")
        found = {**cookies(self.signed_out("GET", "/auth/login")[2]),
                 **cookies(self.signed_out("GET", path, more=login)[2])}
        self.assertEqual(sorted(found), ["teampaste_login", "teampaste_session"])
        for cookie in found.values():
            self.assertTrue(cookie.endswith("; Secure"), cookie)
        challenge = self.check_page_challenge()
        self.assertNotIn("Secure", self.verify(challenge, solve(challenge))[2]["Set-Cookie"])

    def test_same_address_written_otherwise(self):
        names = self.config.host_names | {"teampaste.corp.fr"}
        for url, home, away in (
                ("https://teampaste.corp.fr", ("TeamPaste.Corp.FR", "teampaste.corp.fr.:443"),
                 ("teampaste.corp.fr:80",)),
                ("https://teampaste.corp.fr:443", ("teampaste.corp.fr", "teampaste.corp.fr:443"),
                 ("teampaste.corp.fr:789",)),
                ("https://teampaste.corp.fr:8443", ("teampaste.corp.fr:8443",),
                 ("teampaste.corp.fr", "teampaste.corp.fr:443")),
                ("http://localhost", ("localhost", "LOCALHOST:80"), ("localhost:443",)),
                ("http://[::1]:789", ("[::1]:789",), ("[::1]",))):
            self.server.config = dataclasses.replace(self.config, url=url, host_names=names)
            for host in home:
                self.assertEqual(self.signed_out("GET", "/", headers={"Host": host})[0], 200, (url, host))
            for host in away:
                status, _, headers = self.signed_out("GET", "/", headers={"Host": host})
                self.assertEqual((status, headers["Location"]), (302, url + "/"), (url, host))

    def test_routes_of_the_other_mode(self):
        for cookie in (self.cookie, self.browser_pass):
            self.assertEqual(self.request("POST", "/auth/password", PASSWORD.encode(), {"Cookie": cookie})[0], 404)
            self.assertEqual(self.request("POST", "/auth/login", b"", {"Cookie": cookie})[0], 404)

    def test_log_names_the_account(self):
        with self.log_lines() as lines:
            path, login = self.leave()
            token = value(cookies(self.signed_out("GET", path, more=login)[2])["teampaste_session"])
            mine = {"Cookie": f"{self.browser_pass}; teampaste_session={token}"}
            self.request("POST", "/clip", b"x" * 64, mine)
            self.request("POST", "/auth/logout", b"", mine)
            self.signed_out("GET", path, more=login)
            self.idp.claims = {"email": "eve@other.example"}
            self.sign_in()
            self.idp.answers = {"/token": (500, {})}
            self.sign_in()
        self.assertEqual(lines, [
            "127.0.0.1 ana@corp.fr signed in", "127.0.0.1 ana@corp.fr clip 64 o", "127.0.0.1 ana@corp.fr signed out",
            "127.0.0.1 refused: sign-in unknown, already used or too old",
            "127.0.0.1 eve@other.example refused: account not allowed",
            "127.0.0.1 sign-in provider: the token endpoint answered 500"])
        for secret in (token, login.partition("=")[2], re.search(r"code=([^&]+)", path)[1]):
            self.assertNotIn(secret, "".join(lines))

    def test_account_name_cannot_forge_a_log_line(self):
        token = self.server.sessions.create("ana\n10.0.0.9 clear\x1b[2K\u202e")
        with self.log_lines() as lines:
            self.request("POST", "/clear", b"", {"Cookie": f"{self.browser_pass}; teampaste_session={token}"})
        self.assertEqual(lines, ["127.0.0.1 ana?10.0.0.9 clear?[2K? clear"])

    def test_maintenance_prunes_abandoned_sign_ins(self):
        self.server.provider.start()
        with mock.patch.object(self.server.provider, "login_ttl", 0):
            self.server.maintain()
        self.assertEqual(self.server.provider.logins, {})


class OpenTest(ServerTestCase):
    """Without TEAMPASTE_AUTH, nothing asks for a session and the sign-in routes do not exist."""

    def test_no_sign_in(self):
        self.assertIsNone(self.server.sessions)
        self.assertIsNone(self.server.provider)
        self.assertIn(b'data-auth="none" data-user=""', self.request("GET", "/")[1])
        for path in ("/auth/login", "/auth/callback", "/auth/password", "/auth/logout"):
            self.assertEqual(self.request("GET", path)[0], 404, path)
            self.assertEqual(self.request("POST", path, b"x")[0], 404, path)
        self.assertFalse((self.data / "sessions.json").exists())
        with self.raw_request(b"GET /auth/login HTTP/1.1\r\n\r\n") as sock:
            sock.shutdown(socket.SHUT_WR)
            self.assertIn(b" 403 ", sock.recv(65536).partition(b"\r\n")[0])  # the browser check stays in front


if __name__ == "__main__":
    unittest.main()
