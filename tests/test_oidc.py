"""Signing in with an OpenID Connect provider: the module on its own, against a fake provider on loopback."""

import base64
import os
import ssl
import subprocess
import sys
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from fake_idp import DISCOVERY, FakeProvider, b64url
from helpers import ROOT

from teampaste.oidc import LoginRefused, Provider, ProviderDown, is_safe

TESTS = Path(__file__).resolve().parent
CALLBACK = "http://127.0.0.1:789/auth/callback"
SECRET = "a:b c%é+/s3cret"  # noqa: S105 - every character that breaks a careless Basic header
TENANT = "https://login.microsoftonline.com/6f1c0a52-0000-4000-8000-000000000001/v2.0"


def query(address):
    return urllib.parse.parse_qs(urllib.parse.urlsplit(address).query)


class OidcTestCase(unittest.TestCase):
    def setUp(self):
        self.idp = FakeProvider(client_secret=SECRET).start()
        self.addCleanup(self.idp.stop)
        self.provider = self.new_provider()

    def new_provider(self, **options):
        provider = Provider(self.idp.issuer, "teampaste", SECRET, CALLBACK, **options)
        provider.timeout = 2
        return provider

    def callback(self, provider=None):
        """A sign-in up to the browser coming back: (state, callback parameters)."""
        state, address = (provider or self.provider).start()
        return state, query(self.idp.approve(address))

    def sign_in(self, provider=None, **claims):
        self.idp.claims = claims
        state, params = self.callback(provider)
        return (provider or self.provider).finish(params, state)

    def refused(self, params, browser_state, provider=None):
        with self.assertRaises(LoginRefused) as caught:
            (provider or self.provider).finish(params, browser_state)
        self.assert_discreet(caught.exception, params)
        return caught.exception

    def assert_discreet(self, error, params=None):
        for value in [SECRET, urllib.parse.quote_plus(SECRET), *filter(None, (params or {}).get("code", []))]:
            self.assertNotIn(value, str(error))

    def refused_claims(self, provider=None, **claims):
        with self.assertRaises(LoginRefused, msg=claims) as caught:
            self.sign_in(provider, **claims)
        return caught.exception

    def down(self, call, *args):
        with self.assertRaises(ProviderDown) as caught:
            call(*args)
        self.assert_discreet(caught.exception)
        return str(caught.exception)


class StartTest(OidcTestCase):
    def test_nothing_is_asked_before_the_first_sign_in(self):
        self.assertEqual(self.idp.requests, [])

    def test_authorization_request(self):
        state, address = self.provider.start()
        self.assertTrue(address.startswith(self.idp.issuer + "/authorize?"))
        asked = {name: values[0] for name, values in query(address).items()}
        nonce, challenge = asked.pop("nonce"), asked.pop("code_challenge")
        self.assertEqual(asked, {"response_type": "code", "client_id": "teampaste", "redirect_uri": CALLBACK,
                                 "scope": "openid profile email", "state": state, "code_challenge_method": "S256"})
        self.assertEqual(len({state, nonce, challenge}), 3)
        self.assertGreaterEqual(min(map(len, (state, nonce, challenge))), 43)
        self.assertNotIn(self.provider.logins[state][2], address)  # the verifier stays here

    def test_each_sign_in_has_its_own_values(self):
        first, second = query(self.provider.start()[1]), query(self.provider.start()[1])
        for name in ("state", "nonce", "code_challenge"):
            self.assertNotEqual(first[name], second[name])

    def test_endpoint_with_a_query(self):
        self.idp.discovery = {"authorization_endpoint": self.idp.issuer + "/authorize?p=policy"}
        self.assertEqual(query(self.provider.start()[1])["p"], ["policy"])

    def test_labels(self):
        for issuer, label, brand in (
                (TENANT, "Microsoft", "microsoft"),
                ("https://login.microsoftonline.us/t/v2.0", "Microsoft", "microsoft"),
                ("https://login.partner.microsoftonline.cn/t/v2.0", "Microsoft", "microsoft"),
                ("https://accounts.google.com", "Google", "google"),
                ("https://sso.corp.fr:8443/realms/corp", "sso.corp.fr", "other"),
                ("https://login.microsoftonline.com.evil.org/t", "login.microsoftonline.com.evil.org", "other")):
            provider = Provider(issuer, "teampaste", SECRET, CALLBACK)
            self.assertEqual((provider.label, provider.brand), (label, brand))
            self.assertTrue((ROOT / f"web/static/providers/{brand}.svg").is_file())


class DiscoveryTest(OidcTestCase):
    def test_kept_for_a_while(self):
        self.sign_in()
        self.sign_in()
        self.assertEqual(self.idp.requests.count(DISCOVERY), 1)
        self.provider.discovery_ttl = 0
        self.provider.start()
        self.assertEqual(self.idp.requests.count(DISCOVERY), 2)

    def test_failure_is_not_kept(self):
        self.idp.answers[DISCOVERY] = 503, {}
        self.assertIn("503", self.down(self.provider.start))
        self.idp.answers.clear()
        self.provider.start()

    def test_issuer_with_a_final_slash(self):
        self.idp.issuer += "/"
        self.idp.discovery = {"authorization_endpoint": self.idp.issuer + "authorize",
                              "token_endpoint": self.idp.issuer + "token"}
        self.assertEqual(self.sign_in(self.new_provider()), "ana@corp.fr")

    def test_other_issuer(self):
        for issuer in (self.idp.issuer + "/", "https://evil.example", None, 5):
            self.idp.discovery = {"issuer": issuer}
            self.assertIn("issuer", self.down(self.provider.start))

    def test_endpoints_must_be_https(self):
        for name in ("authorization_endpoint", "token_endpoint"):
            for url in ("http://sso.corp.fr/x", "ftp://127.0.0.1/x", "file:///etc/passwd", "/x", "", None, 5):
                self.idp.discovery = {name: url}
                self.assertIn(name, self.down(self.provider.start))

    def test_issuer_must_be_https(self):
        self.assertIn("https", self.down(Provider("http://sso.corp.fr", "teampaste", SECRET, CALLBACK).start))

    def test_safe_addresses(self):
        for url in ("https://sso.corp.fr", "https://sso.corp.fr:8443/a?b=c", "http://localhost:1/x",
                    "http://127.8.9.1/x", "http://[::1]:80/x"):
            self.assertTrue(is_safe(url), url)
        for url in ("http://10.0.0.1/x", "http://localhost.evil.example/", "http://localhost@evil.example/",
                    "https://", "https://a/\r\nSet-Cookie: x", "https://a/\t", "https://a/ b", "https://a/#b",
                    "https://é.fr/", "https://[::1", "javascript:alert(1)"):
            self.assertFalse(is_safe(url), url)

    def test_answers_that_are_not_openid_connect(self):
        for body in (b"<html>", b"[]", b"null", b"\xff\xfe", b"", b"[" * 200_000):
            self.idp.answers[DISCOVERY] = 200, body
            self.assertIn("JSON", self.down(self.provider.start))

    def test_oversize_answer(self):
        self.provider.max_answer = 2000
        self.idp.answers[DISCOVERY] = 200, b" " * 2001
        self.assertIn("large", self.down(self.provider.start))

    def test_redirects_are_not_followed(self):
        for status in (301, 302, 307):
            self.idp.answers[DISCOVERY] = status, {}
            self.assertIn(str(status), self.down(self.provider.start))
        self.assertNotIn("/elsewhere", self.idp.requests)

    def test_unreachable(self):
        self.idp.stop()
        self.down(self.provider.start)

    def test_silent_provider(self):
        self.provider.timeout = 0.1
        self.idp.delay = 3
        started = time.monotonic()
        self.down(self.provider.start)
        self.assertLess(time.monotonic() - started, 2)

    def test_answer_that_trickles_in(self):
        """Each byte restarts the socket timeout: the whole answer has a deadline too."""
        self.provider.timeout = 0.2
        self.idp.delay = 0.05
        self.idp.answers[DISCOVERY] = 200, [b" "] * 100
        started = time.monotonic()
        self.assertIn("slow", self.down(self.provider.start))
        self.assertLess(time.monotonic() - started, 3)

    def test_not_http(self):
        def banner(handler, status):
            handler.wfile.write(b"SSH-2.0\r\n")
        with mock.patch("fake_idp.FakeHandler.send_response", banner):
            self.down(self.provider.start)

    def test_no_request_is_made_with_the_lock_held(self):
        """Otherwise one slow provider would stop every page that signs in."""
        held, request = [], self.provider.request

        def watched(*args):
            held.append(self.provider.lock.locked())
            return request(*args)
        with mock.patch.object(self.provider, "request", watched):
            self.sign_in()
        self.assertEqual(held, [False, False])

    def test_loopback_goes_past_the_proxy(self):
        with mock.patch.dict(os.environ, {"http_proxy": "http://127.0.0.1:1", "no_proxy": "", "NO_PROXY": ""}):
            self.assertEqual(self.sign_in(), "ana@corp.fr")


class TlsTest(unittest.TestCase):
    def setUp(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(TESTS / "tls" / "cert.pem", TESTS / "tls" / "key.pem")
        self.idp = FakeProvider(client_secret=SECRET, tls=context).start()
        self.addCleanup(self.idp.stop)

    def provider(self):
        return Provider(self.idp.issuer, "teampaste", SECRET, CALLBACK)

    def test_unknown_authority(self):
        with mock.patch.object(self.idp.server, "handle_error"), self.assertRaises(ProviderDown) as caught:
            self.provider().start()
        self.assertIn("CERTIFICATE_VERIFY_FAILED", str(caught.exception))

    def test_internal_authority(self):
        with mock.patch.dict(os.environ, {"SSL_CERT_FILE": str(TESTS / "tls" / "cert.pem")}):
            provider = self.provider()
        self.assertTrue(provider.start()[1].startswith("https://127.0.0.1:"))


class CallbackTest(OidcTestCase):
    def test_sign_in(self):
        self.assertEqual(self.sign_in(), "ana@corp.fr")
        self.assertEqual(self.provider.logins, {})

    def test_callback_without_iss(self):
        self.idp.send_iss = False
        self.assertEqual(self.sign_in(), "ana@corp.fr")

    def test_state_works_once(self):
        state, params = self.callback()
        self.provider.finish(params, state)
        self.refused(params, state)
        self.assertEqual(self.idp.requests.count("/token"), 1)

    def test_a_failed_attempt_uses_the_state_up(self):
        state, params = self.callback()
        self.refused({"state": [state]}, state)
        self.refused(params, state)
        self.assertNotIn("/token", self.idp.requests)

    def test_another_browser_cannot_finish_nor_spoil_a_sign_in(self):
        state, params = self.callback()
        other = self.provider.start()[0]
        for browser_state in (other, "", None, state[:-1], "é"):
            self.refused(params, browser_state)
        self.assertEqual(self.provider.finish(params, state), "ana@corp.fr")

    def test_state_missing_twice_or_unknown(self):
        state, params = self.callback()
        self.refused({**params, "state": [state, state]}, state)
        self.refused({**params, "state": []}, state)
        self.refused({**params, "state": [""]}, "")
        self.refused({"code": params["code"]}, state)
        self.refused({"code": params["code"]}, None)
        self.refused({}, None)
        self.refused({**params, "state": ["made-up"]}, "made-up")
        self.assertEqual(self.provider.finish(params, state), "ana@corp.fr")

    def test_state_too_old(self):
        state, params = self.callback()
        self.provider.login_ttl = 0
        self.refused(params, state)

    def test_prune(self):
        self.provider.start()
        self.provider.prune()
        self.assertEqual(len(self.provider.logins), 1)
        self.provider.login_ttl = 0
        self.provider.prune()
        self.assertEqual(self.provider.logins, {})

    def test_oldest_sign_in_leaves_first(self):
        self.provider.max_logins = 2
        first, params = self.callback()
        second, third = self.provider.start()[0], self.provider.start()[0]
        self.assertEqual(list(self.provider.logins), [second, third])
        self.refused(params, first)

    def test_iss_must_be_the_issuer(self):
        for iss in (["https://evil.example"], [self.idp.issuer] * 2, []):
            state, params = self.callback()
            self.refused({**params, "iss": iss}, state)
        self.assertNotIn("/token", self.idp.requests)

    def test_error_from_the_provider(self):
        self.idp.error = "access_denied"
        state, params = self.callback()
        self.assertIn("access_denied", str(self.refused(params, state)))

    def test_error_wins_over_a_code_and_stays_out_of_the_log(self):
        for error in (["x\n10.0.0.1 forged line"], ["a", "b"], ["x" * 65], [""]):
            state, params = self.callback()
            self.assertIn("unnamed error", str(self.refused({**params, "error": error}, state)))
        self.assertNotIn("/token", self.idp.requests)

    def test_code_missing_or_twice(self):
        for code in ([], [""], ["code-1", "code-2"]):
            state, params = self.callback()
            self.refused({**params, "code": code}, state)
        self.assertNotIn("/token", self.idp.requests)


class TokenEndpointTest(OidcTestCase):
    def token_request(self):
        """Form and Authorization header of a sign-in."""
        with mock.patch.object(self.provider, "request", wraps=self.provider.request) as request:
            self.assertEqual(self.sign_in(), "ana@corp.fr")
        return request.call_args[0][1:]

    def test_basic_by_default(self):
        for methods in (["client_secret_basic"], ["client_secret_post", "client_secret_basic"], None, "odd"):
            self.idp.discovery = {"token_endpoint_auth_methods_supported": methods}
            self.provider = self.new_provider()
            form, headers = self.token_request()
            self.assertNotIn("client_secret", form)
            pair = base64.b64decode(headers["Authorization"][len("Basic "):]).decode()
            self.assertEqual(pair, "teampaste:" + urllib.parse.quote_plus(SECRET))

    def test_post_when_basic_is_not_listed(self):
        self.idp.auth_methods = ["client_secret_post"]
        form, headers = self.token_request()
        self.assertEqual((form["client_id"], form["client_secret"], headers), ("teampaste", SECRET, {}))

    def test_wrong_secret(self):
        self.idp.client_secret += "changed"
        state, params = self.callback()
        self.assertIn("invalid_client", str(self.refused(params, state)))

    def test_codes_the_provider_refuses(self):
        state, params = self.callback()
        self.refused({**params, "code": ["made-up"]}, state)
        first, params = self.callback()
        self.provider.finish(params, first)
        self.assertIn("invalid_grant", str(self.refused({**params, "state": [second := self.callback()[0]]}, second)))

    def test_code_of_another_sign_in(self):
        """PKCE: a stolen code is worth nothing with the verifier of another sign-in."""
        _, stolen = self.callback()
        state, params = self.callback()
        self.assertIn("invalid_grant", str(self.refused({**params, "code": stolen["code"]}, state)))

    def test_failures(self):
        for status, body in ((500, {"error": "server_error"}), (503, b"busy"), (302, {}), (400, b"<html>"),
                             (404, {}), (400, {"error": 5}), (200, b"<html>"), (200, {}), (200, []),
                             (200, {"id_token": None}), (200, {"id_token": ["a.b.c"]})):
            state, params = self.callback()
            self.idp.answers["/token"] = status, body
            self.down(self.provider.finish, params, state)
            self.down_state_is_used(params, state)
        self.assertNotIn("/elsewhere", self.idp.requests)

    def down_state_is_used(self, params, state):
        self.idp.answers.clear()
        self.refused(params, state)

    def test_error_code_is_cleaned(self):
        self.idp.answers["/token"] = 400, {"error": "bad\nline"}
        state, params = self.callback()
        self.assertIn("unnamed error", str(self.refused(params, state)))

    def test_timeout(self):
        state, params = self.callback()
        self.provider.timeout = 0.1
        self.idp.delay = 0.3
        self.down(self.provider.finish, params, state)

    def test_unreadable_tokens(self):
        for token in ("", "a.b", "a.b.c.d.e", "a.$$$.c", "a.é.c", f"a.{b64url(b'[]')}.c", f"a.{b64url(b'{')}.c",
                      f"a.{b64url(b'[' * 200_000)}.c"):
            self.idp.answers["/token"] = 200, {"id_token": token}
            state, params = self.callback()
            self.assertIn("ID token", self.down(self.provider.finish, params, state))


class ClaimsTest(OidcTestCase):
    def test_issuer(self):
        for issuer in ("https://evil.example", self.idp.issuer + "/", None, 5):
            self.assertIn("issuer", self.down(lambda issuer=issuer: self.sign_in(iss=issuer)))

    def test_audience(self):
        for claims in ({"aud": ["teampaste"]}, {"aud": ["teampaste", "api"], "azp": "teampaste"}):
            self.assertEqual(self.sign_in(**claims), "ana@corp.fr")
        for claims in ({"aud": None}, {"aud": "other"}, {"aud": "teampaste-2"}, {"aud": []}, {"aud": {"teampaste": 1}},
                       {"aud": 5}, {"aud": ["teampaste", "api"]}, {"aud": ["teampaste", 5]},
                       {"aud": ["teampaste", "api"], "azp": "api"}, {"aud": ["api", "web"], "azp": "teampaste"}):
            self.refused_claims(**claims)

    def test_nonce(self):
        for nonce in (None, "other", 5, ""):
            self.refused_claims(nonce=nonce)

    def test_dates(self):
        now = time.time()
        for claims in ({"exp": now - 60}, {"iat": now + 60}, {"exp": now + 5.5}):
            self.assertEqual(self.sign_in(**claims), "ana@corp.fr")
        for claims in ({"exp": now - 121}, {"iat": now + 180}, {"exp": None}, {"iat": None}, {"exp": True},
                       {"iat": True}, {"iat": False}, {"exp": str(now + 300)}, {"iat": [now]},
                       {"exp": float("nan")}, {"iat": float("nan")}):
            self.refused_claims(**claims)

    def test_subject(self):
        for sub in (None, "", 5, "\n"):
            self.refused_claims(sub=sub)

    def test_user_shown(self):
        for claims, user in (({"email": "Ana@Corp.fr"}, "Ana@Corp.fr"),
                             ({"email_verified": False, "preferred_username": "ana"}, "ana"),
                             ({"email_verified": False, "preferred_username": None}, "ana@corp.fr"),
                             ({"email": None, "preferred_username": 5}, "Ana"),
                             ({"email": None, "preferred_username": None, "name": None}, "subject-1"),
                             ({"email": "ana\r\n\u202e@corp.fr"}, "ana@corp.fr"),
                             ({"email": "\n", "preferred_username": "x" * 200}, "x" * 100)):
            self.assertEqual(self.sign_in(**claims), user)


class AllowTest(OidcTestCase):
    def test_everyone_without_a_list(self):
        self.assertEqual(self.sign_in(email="bob@example.com", groups=None), "bob@example.com")

    def test_addresses_and_domains(self):
        provider = self.new_provider(allow=frozenset({"bob@example.com", "@corp.fr"}))
        for email in ("bob@example.com", "Bob@Example.COM", "ana@corp.fr", "ANA@CORP.FR"):
            self.assertEqual(self.sign_in(provider, email=email), email)
        for email in ("eve@example.com", "ana@sub.corp.fr", "ana@corp.fr.evil.example", "ana@evilcorp.fr", "@corp.fr",
                      "corp.fr", "ana@corp.fr@evil.example", "", "ana@\u212aorp.fr", 5, ["ana@corp.fr"], None):
            self.refused_claims(provider, email=email)

    def test_look_alike_characters(self):
        provider = self.new_provider(allow=frozenset({"kim@corp.fr"}))
        self.assertEqual(self.sign_in(provider, email="Kim@corp.fr"), "Kim@corp.fr")
        self.refused_claims(provider, email="\u212aim@corp.fr")  # the Kelvin sign, "k" once lower-cased

    def test_refused_account_is_named(self):
        error = self.refused_claims(self.new_provider(allow=frozenset({"bob@corp.fr"})))
        self.assertEqual(error.user, "ana@corp.fr")
        state, params = self.callback()
        self.assertIsNone(self.refused(params, "other").user)

    def test_only_a_verified_email_counts(self):
        provider = self.new_provider(allow=frozenset({"@corp.fr"}))
        self.assertEqual(self.sign_in(provider, email_verified="true"), "ana@corp.fr")
        for verified in (None, False, "false", "True", 1, "1", [True]):
            self.refused_claims(provider, email_verified=verified)

    def test_groups_and_roles(self):
        provider = self.new_provider(groups=frozenset({"it", "ops"}))
        for claims in ({"groups": ["staff", "it"]}, {"groups": "ops"}, {"groups": None, "roles": ["ops"]},
                       {"roles": "it"}, {"groups": [5, None, "it"]}):
            self.assertEqual(self.sign_in(provider, **claims), "ana@corp.fr")
        for groups in (["staff"], ["IT"], "it ops", [], None, 5, {"it": True}, [["it"]]):
            self.assertEqual(self.refused_claims(provider, groups=groups).user, "ana@corp.fr")

    def test_either_setting_is_enough(self):
        provider = self.new_provider(allow=frozenset({"bob@corp.fr"}), groups=frozenset({"it"}))
        self.sign_in(provider, email="bob@corp.fr")
        self.sign_in(provider, groups=["it"])
        self.refused_claims(provider)


class EntraTest(OidcTestCase):
    """The fake provider cannot have Microsoft's host name: the claims are given directly."""

    def admit(self, claims, **options):
        return Provider(TENANT, "teampaste", SECRET, CALLBACK, **options).admit({"sub": "s", **claims})

    def test_username_counts_not_the_email(self):
        corp = frozenset({"@corp.fr"})
        self.assertEqual(self.admit({"preferred_username": "Ana@corp.fr", "email": "a@b.c"}, allow=corp), "Ana@corp.fr")
        for claims in ({"preferred_username": "eve@evil.example", "email": "ana@corp.fr", "email_verified": True},
                       {"email": "ana@corp.fr", "email_verified": True}, {"preferred_username": "corp.fr"}):
            with self.assertRaises(LoginRefused):
                self.admit(claims, allow=corp)

    def test_other_providers_username_never_counts(self):
        self.refused_claims(self.new_provider(allow=frozenset({"@corp.fr"})), email=None)

    def test_too_many_groups(self):
        overage = {"preferred_username": "ana@corp.fr", "_claim_names": {"groups": "src1"},
                   "_claim_sources": {"src1": {"endpoint": "https://graph.example/"}}}
        with self.assertRaises(LoginRefused) as caught:
            self.admit(overage, groups=frozenset({"it"}))
        self.assertIn("too many groups", str(caught.exception))
        self.assertEqual(caught.exception.user, "ana@corp.fr")
        self.assertEqual(self.admit({**overage, "roles": ["it"]}, groups=frozenset({"it"})), "ana@corp.fr")


class GoogleTest(unittest.TestCase):
    """The claims are given directly, as for Entra ID."""

    def admit(self, claims, issuer="https://accounts.google.com", **options):
        claims = {"sub": "s", "email_verified": True, **claims}
        return Provider(issuer, "teampaste", SECRET, CALLBACK, **options).admit(claims)

    def test_company_address_needs_a_workspace_account(self):
        for allow in ("@corp.fr", "ana@corp.fr"):
            allow = frozenset({allow})
            self.assertEqual(self.admit({"email": "ana@corp.fr", "hd": "corp.fr"}, allow=allow), "ana@corp.fr")
            for hd in ({}, {"hd": None}, {"hd": ""}, {"hd": " "}, {"hd": True}, {"hd": ["corp.fr"]}):
                with self.assertRaises(LoginRefused, msg=hd) as caught:
                    self.admit({"email": "ana@corp.fr", **hd}, allow=allow)
                self.assertEqual(caught.exception.user, "ana@corp.fr")

    def test_workspace_account_of_another_domain(self):
        with self.assertRaises(LoginRefused):
            self.admit({"email": "eve@evil.example", "hd": "evil.example"}, allow=frozenset({"@corp.fr"}))

    def test_gmail_needs_no_workspace(self):
        for email in ("ana@gmail.com", "Ana@Gmail.com", "ana@googlemail.com"):
            self.assertEqual(self.admit({"email": email}, allow=frozenset({email.lower()})), email)
        for email in ("ana@notgmail.com", "ana@gmail.com.evil.example"):
            with self.assertRaises(LoginRefused):
                self.admit({"email": email}, allow=frozenset({email}))

    def test_email_must_still_be_verified(self):
        for claims in ({"email": "ana@gmail.com"}, {"email": "ana@corp.fr", "hd": "corp.fr"}):
            with self.assertRaises(LoginRefused):
                self.admit({**claims, "email_verified": False}, allow=frozenset({claims["email"]}))

    def test_other_providers_need_no_hd(self):
        user = self.admit({"email": "ana@corp.fr"}, issuer="https://sso.corp.fr", allow=frozenset({"@corp.fr"}))
        self.assertEqual(user, "ana@corp.fr")


class FakeProviderTest(OidcTestCase):
    """The fake is only worth something if it refuses what a real provider refuses."""

    def test_authorization_request_is_checked(self):
        _, address = self.provider.start()
        for wrong in ({"client_id": "other"}, {"code_challenge_method": "plain"}, {"scope": "email"},
                      {"response_type": "token"}, {"redirect_uri": "x"}):
            asked = {**{name: values[0] for name, values in query(address).items()}, **wrong}
            with self.assertRaisesRegex(AssertionError, "invalid_request"):
                self.idp.approve(self.idp.issuer + "/authorize?" + urllib.parse.urlencode(asked))

    def test_redirect_uri_is_checked(self):
        state, params = self.callback()
        self.provider.redirect_uri += "/other"
        self.assertIn("invalid_grant", str(self.refused(params, state)))

    def test_command_line(self):
        command = [sys.executable, str(TESTS / "fake_idp.py"), "--port", "0", "--client-secret", SECRET,
                   "--user", "zoe@corp.fr"]
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
            try:
                issuer = process.stdout.readline().split()[-1]
                self.assertTrue(issuer.startswith("http://localhost:"))
                provider = Provider(issuer, "teampaste", SECRET, CALLBACK)
                state, address = provider.start()
                self.assertEqual(provider.finish(query(self.idp.approve(address)), state), "zoe@corp.fr")
            finally:
                process.terminate()


if __name__ == "__main__":
    unittest.main()
