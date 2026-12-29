"""Who may use TeamPaste: networks, host names, origins and the one-time browser check."""

import dataclasses
import ipaddress
import time
import unittest

from helpers import ServerTestCase, proof_ok, solve

from teampaste.check import CHALLENGE_TTL, PASS_RENEW, PASS_TTL

TOKEN = "0123456789abcdef0123"  # noqa: S105  (test value)


class AccessTest(ServerTestCase):
    def with_token(self):
        self.server.config = dataclasses.replace(self.config, token=TOKEN)

    def bearer(self, token=TOKEN):
        return {"Authorization": f"Bearer {token}"}

    def test_token_gives_scripts_access(self):
        """With TEAMPASTE_TOKEN set, a script reads, shares, uploads and downloads without the browser check."""
        self.with_token()
        auth = self.bearer()
        self.assertEqual(self.request("POST", "/clip", "Get-Disk | où".encode(), headers=auth, browser=False)[0], 200)
        self.assertEqual(self.request("GET", "/raw", headers=auth, browser=False)[1].decode(), "Get-Disk | où")
        self.assertEqual(self.request("POST", "/up?name=log.txt", b"log", headers=auth, browser=False)[:2],
                         (200, b"log.txt"))
        self.assertEqual(self.request("GET", "/f/log.txt", headers=auth, browser=False)[:2], (200, b"log"))
        self.assertEqual(self.request("GET", "/raw", headers={"Authorization": "bearer " + TOKEN}, browser=False)[0],
                         200)

    def test_wrong_or_unset_token_is_refused(self):
        for auth in (self.bearer("0123456789abcdef0124"), self.bearer(""), {"Authorization": "Basic " + TOKEN}):
            self.with_token()
            self.assertEqual(self.request("GET", "/raw", headers=auth, browser=False)[0], 403)
            # A wrong token is refused even next to a valid browser pass.
            self.assertEqual(self.request("GET", "/raw", headers=auth)[0], 403)
        self.server.config = self.config  # no token set: the header never opens anything
        self.assertEqual(self.request("GET", "/raw", headers=self.bearer(), browser=False)[0], 403)
        self.assertEqual(self.request("GET", "/raw")[0], 200)

    def test_wrong_tokens_count_towards_a_block(self):
        self.with_token()
        self.server.shield.exempt = []
        statuses = {self.request("GET", "/raw", headers=self.bearer("x" * 20), browser=False)[0] for _ in range(40)}
        self.assertEqual(statuses, {403})
        self.assertTrue(self.server.shield.ban_left("127.0.0.1"))
        self.assertEqual(self.request("GET", "/raw", headers=self.bearer(), browser=False)[0], 403)

    def test_cross_site_post_refused(self):
        self.assertEqual(self.request("POST", "/clear", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/clear", headers={"Origin": "null"})[0], 403)
        same = {"Origin": self.base}
        self.assertEqual(self.request("POST", "/clip", b"ok", headers=same)[0], 200)

    def test_unknown_host_refused(self):
        self.assertEqual(self.request("GET", "/api", headers={"Host": "rebind.evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api", headers={"Host": "localhost:789"})[0], 200)
        self.assertEqual(self.request("GET", "/api", headers={"Host": "192.168.1.20:789"})[0], 200)
        self.assertEqual(self.request("GET", "/api", headers={"Host": "[::1]:789"})[0], 200)

    def test_network_restriction(self):
        config = self.server.config
        self.server.config = dataclasses.replace(config, allowed_networks=(ipaddress.ip_network("10.0.0.0/8"),))
        self.assertEqual(self.request("GET", "/api")[0], 403)
        self.server.config = dataclasses.replace(config, allowed_networks=None)
        self.assertEqual(self.request("GET", "/api")[0], 200)

    def test_unknown_routes(self):
        self.assertEqual(self.request("GET", "/nope")[0], 404)
        self.assertEqual(self.request("POST", "/nope", b"")[0], 404)

    def test_scripts_without_check_are_refused(self):
        for path in ("/api", "/raw", "/events", "/f/x"):
            self.assertEqual(self.request("GET", path, browser=False)[0], 403, path)
        self.assertEqual(self.request("POST", "/clear", browser=False)[0], 403)
        self.assertEqual(self.request("GET", "/static/verify.js", browser=False)[0], 200)
        forged = {"Cookie": "teampaste_pass=9999999999.deadbeef"}
        self.assertEqual(self.request("GET", "/api", headers=forged, browser=False)[0], 403)

    def test_browser_check(self):
        challenge = self.check_page_challenge()
        nonce = solve(challenge)
        status, _, headers = self.verify(challenge, nonce)
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn(f"Max-Age={PASS_TTL}", cookie)
        self.assertNotIn("Secure", cookie)
        passed = {"Cookie": cookie.split(";")[0]}
        self.assertIn(b'id="root"', self.request("GET", "/", headers=passed, browser=False)[1])
        self.assertEqual(self.request("GET", "/api", headers=passed, browser=False)[0], 200)
        # A solved challenge works once.
        self.assertEqual(self.verify(challenge, nonce)[0], 403)

    def test_browser_check_rejects_bad_proofs(self):
        challenge = self.check_page_challenge()
        wrong = next(n for n in range(10 ** 6) if not proof_ok(challenge, n))
        self.assertEqual(self.verify(challenge, str(wrong))[0], 403)
        issued, rand, bits, sig = challenge.split(".")
        forged = f"{issued}.{rand}.{bits}.{'0' * len(sig)}"
        self.assertEqual(self.verify(forged, solve(forged))[0], 403)
        easier = f"{issued}.{rand}.1.{sig}"  # lowering the difficulty breaks the signature
        self.assertEqual(self.verify(easier, solve(easier))[0], 403)
        old = f"{int(issued) - CHALLENGE_TTL - 5}.{rand}.{bits}"
        old = f"{old}.{self.server.check.sign('challenge:' + old)}"
        self.assertEqual(self.verify(old, solve(old))[0], 403)
        self.assertEqual(self.verify("not.a.challenge", "1")[0], 403)
        self.assertEqual(self.request("POST", "/verify", b"not json", browser=False)[0], 403)

    def test_pass_renewed_silently(self):
        check = self.server.check
        issued = str(int(time.time()) - PASS_RENEW - 60)
        aging = {"Cookie": f"teampaste_pass={issued}.{check.sign('pass:' + issued)}"}
        status, _, headers = self.request("GET", "/api", headers=aging, browser=False)
        self.assertEqual(status, 200)
        renewed = headers["Set-Cookie"]
        self.assertIn(f"Max-Age={PASS_TTL}", renewed)
        self.assertEqual(check.pass_age(renewed.split(";")[0].split("=", 1)[1]) // 60, 0)
        self.assertIsNone(self.request("GET", "/api")[2]["Set-Cookie"])

    def test_check_gets_harder_under_load(self):
        check = self.server.check
        check.busy = 2
        self.assertEqual([check.difficulty() for _ in range(8)], [8, 8, 9, 9, 10, 10, 10, 10])
        challenge = self.check_page_challenge()
        self.assertEqual(challenge.split(".")[2], "10")
        self.assertEqual(self.verify(challenge, solve(challenge))[0], 200)

    def test_expired_pass_refused(self):
        issued = str(int(time.time()) - PASS_TTL - 1)
        old = {"Cookie": f"teampaste_pass={issued}.{self.server.check.sign('pass:' + issued)}"}
        self.assertEqual(self.request("GET", "/api", headers=old, browser=False)[0], 403)

    def test_solved_challenges_are_forgotten_later(self):
        challenge = self.check_page_challenge()
        self.assertEqual(self.verify(challenge, solve(challenge))[0], 200)
        check = self.server.check
        check.used[challenge] -= CHALLENGE_TTL + 1
        self.server.maintain()
        self.assertNotIn(challenge, check.used)


if __name__ == "__main__":
    unittest.main()
