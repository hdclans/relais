"""Check a running server in password mode as a browser would, for the docker CI job:

    PASSWORD=<password> SSL_CERT_FILE=tests/tls/cert.pem python3 tests/check_password_mode.py https://127.0.0.1:789

Unlike curl, it solves the browser check. The password must be the server's, and SSL_CERT_FILE names the
certificate to trust.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

from helpers import solve


def main(base, password):
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(CookieJar()))

    def ask(path, body=None):
        try:
            with opener.open(base + path, data=body, timeout=10) as res:
                return res.status, res.read().decode()
        except urllib.error.HTTPError as err:
            with err:
                return err.code, err.read().decode()

    challenge = re.search(r'data-challenge="([^"]+)"', ask("/")[1]).group(1)
    proof = json.dumps({"challenge": challenge, "nonce": solve(challenge)}).encode()
    for what, path, body, wanted in (
        ("browser check", "/verify", proof, 200),
        ("content without a session", "/raw", None, 401),
        ("wrong password", "/auth/password", b"not the password", 403),
        ("right password", "/auth/password", password.encode(), 200),
        ("content with a session", "/raw", None, 200),
        ("sign out", "/auth/logout", b"", 200),
        ("content after signing out", "/raw", None, 401),
    ):
        status, _ = ask(path, body)
        print(f"{what}: {status}", flush=True)
        if status != wanted:
            sys.exit(f"{what}: {status}, expected {wanted}")


if __name__ == "__main__":
    main(sys.argv[1], os.environ["PASSWORD"])
