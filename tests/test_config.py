"""Reading RELAIS_* variables."""

import ipaddress
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts the project on sys.path)

from relais.config import MB, ROOT, Config, ConfigError

HTTPS = {"RELAIS_TLS_CERT": "relais.crt"}  # every sign-in mode needs it
PASSWORD = {**HTTPS, "RELAIS_AUTH": "password", "RELAIS_PASSWORD": "Réseau du 3e"}
OIDC = {
    **HTTPS,
    "RELAIS_AUTH": "oidc", "RELAIS_URL": "https://relais.corp.fr", "RELAIS_OIDC_ISSUER": "https://sso.corp.fr/realms/main",
    "RELAIS_OIDC_CLIENT_ID": "relais", "RELAIS_OIDC_CLIENT_SECRET": "s3cret of the tests",
}
ENTRA = "https://login.microsoftonline.com/"
PASSWORD_VARIABLES = ("RELAIS_PASSWORD", "RELAIS_PASSWORD_FILE")
OIDC_VARIABLES = (
    "RELAIS_URL", "RELAIS_OIDC_ISSUER", "RELAIS_OIDC_CLIENT_ID", "RELAIS_OIDC_CLIENT_SECRET",
    "RELAIS_OIDC_CLIENT_SECRET_FILE", "RELAIS_OIDC_ALLOW", "RELAIS_OIDC_GROUPS",
)


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        config = Config.from_env({})
        self.assertEqual((config.host, config.port, config.lang), ("0.0.0.0", 789, "auto"))
        self.assertEqual(config.data, ROOT / "data")
        self.assertEqual((config.max_upload, config.max_storage, config.ttl), (200 * MB, 2048 * MB, 168 * 3600))
        self.assertIn(ipaddress.ip_network("192.168.0.0/16"), config.allowed_networks)
        self.assertIn("localhost", config.host_names)
        self.assertIsNone(config.tls_cert)
        self.assertIsNone(config.token)

    def test_values(self):
        config = Config.from_env({
            "RELAIS_HOST": "127.0.0.1", "RELAIS_PORT": "8080", "RELAIS_DIR": "/srv/relais",
            "RELAIS_MAX_UPLOAD": "10", "RELAIS_MAX_STORAGE": "100", "RELAIS_TTL": "0.5",
            "RELAIS_ALLOW": "10.0.10.0/24, 10.8.0.1", "RELAIS_HOSTS": "Relais.Example.lan., other",
            "RELAIS_LANG": " EN ", "RELAIS_TLS_CERT": "/etc/c.pem", "RELAIS_TLS_KEY": "",
        })
        self.assertEqual((config.host, config.port, config.data), ("127.0.0.1", 8080, Path("/srv/relais")))
        self.assertEqual((config.max_upload, config.max_storage, config.ttl), (10 * MB, 100 * MB, 1800))
        self.assertEqual(config.allowed_networks, (ipaddress.ip_network("10.0.10.0/24"),
                                                   ipaddress.ip_network("10.8.0.1/32")))
        self.assertTrue({"relais.example.lan", "other", "localhost"} <= config.host_names)
        self.assertEqual((config.lang, config.tls_cert, config.tls_key), ("en", "/etc/c.pem", None))
        self.assertIsNone(Config.from_env({"RELAIS_ALLOW": "any"}).allowed_networks)
        config = Config.from_env({"RELAIS_TOKEN": " 0123456789abcdef "})
        self.assertEqual(config.token, "0123456789abcdef")
        self.assertNotIn("0123456789abcdef", repr(config))

    def test_errors_name_the_variable(self):
        for env, message in (
            ({"RELAIS_PORT": "abc"}, "RELAIS_PORT must be a number"),
            ({"RELAIS_PORT": "70000"}, "RELAIS_PORT must be between"),
            ({"RELAIS_MAX_UPLOAD": "-1"}, "RELAIS_MAX_UPLOAD must not be negative"),
            ({"RELAIS_TTL": "soon"}, "RELAIS_TTL must be a number"),
            ({"RELAIS_ALLOW": "10.0.0.300/8"}, "RELAIS_ALLOW"),
            ({"RELAIS_LANG": "de"}, "RELAIS_LANG must be one of: auto, fr, en"),
            ({"RELAIS_TOKEN": "short"}, "RELAIS_TOKEN must be at least 16"),
            ({"RELAIS_TOKEN": "0123456789 abcdef"}, "RELAIS_TOKEN"),
        ):
            with self.assertRaisesRegex(ConfigError, message):
                Config.from_env(env)


class AuthConfigTest(unittest.TestCase):
    def refused(self, message, *settings):
        env = {}
        for values in settings:
            env.update(values)
        with self.assertRaisesRegex(ConfigError, message) as refusal:
            Config.from_env(env)
        return str(refusal.exception)

    def file(self, data):
        with tempfile.NamedTemporaryFile(prefix="relais-secret-", delete=False) as out:
            out.write(data)
        self.addCleanup(Path(out.name).unlink)
        return out.name

    def test_empty_values_count_as_unset(self):
        """Compose passes every variable, most of them empty: the server stays as open as in 1.0.0."""
        plain, empty = Config.from_env({}), Config.from_env(
            {name: " " for name in ("RELAIS_AUTH", "RELAIS_SESSION", *PASSWORD_VARIABLES, *OIDC_VARIABLES)})
        self.assertEqual(plain, empty)
        self.assertEqual((plain.auth, plain.url, plain.password, plain.oidc_issuer), ("none", None, None, None))
        self.assertEqual(plain.oidc_allow | plain.oidc_groups, frozenset())

    def test_password_mode(self):
        config = Config.from_env({**PASSWORD, "RELAIS_AUTH": " Password "})
        self.assertEqual((config.auth, config.password, config.session), ("password", "Réseau du 3e", 720 * 3600))
        self.assertNotIn("Réseau", repr(config))
        self.assertEqual(Config.from_env({**PASSWORD, "RELAIS_SESSION": "0.5"}).session, 1800)

    def test_sign_in_needs_https(self):
        for mode in (PASSWORD, OIDC):
            for host in ({}, {"RELAIS_HOST": ""}, {"RELAIS_HOST": "192.168.1.10"}, {"RELAIS_HOST": "::"}):
                message = self.refused("needs HTTPS", mode, host, {"RELAIS_TLS_CERT": ""})
                self.assertNotIn("Réseau", message)
            for host in ("127.0.0.1", "::1", "localhost"):  # nothing leaves the machine
                self.assertIsNone(Config.from_env({**mode, "RELAIS_TLS_CERT": "", "RELAIS_HOST": host}).tls_cert)
        self.assertEqual(Config.from_env({"RELAIS_TOKEN": "token-of-the-tests"}).auth, "none")  # as in 1.0.0

    def test_password_file(self):
        """Only the final newline goes: the spaces belong to the password."""
        for data, password in ((b" twelve chars \n", " twelve chars "), (b"twelve chars\r\n", "twelve chars"),
                               ("Réseau du 3e".encode(), "Réseau du 3e")):
            config = Config.from_env({**HTTPS, "RELAIS_AUTH": "password", "RELAIS_PASSWORD_FILE": self.file(data)})
            self.assertEqual(config.password, password)

    def test_bad_passwords(self):
        mode = {"RELAIS_AUTH": "password"}
        self.refused("RELAIS_PASSWORD must be at least 10", mode)
        self.refused("RELAIS_PASSWORD must be at least 10", mode, {"RELAIS_PASSWORD": "123456789"})
        self.refused("RELAIS_PASSWORD must be at least 10", mode, {"RELAIS_PASSWORD": "short" + " " * 9})
        self.refused("at most 1024 bytes", mode, {"RELAIS_PASSWORD": "é" * 513})
        self.refused("RELAIS_PASSWORD must be one line", mode, {"RELAIS_PASSWORD_FILE": self.file(b"twelve chars\n\n")})
        self.refused("RELAIS_PASSWORD_FILE", mode, {"RELAIS_PASSWORD_FILE": self.file(b"")})
        self.refused("RELAIS_PASSWORD_FILE: .*No such file", mode, {"RELAIS_PASSWORD_FILE": "/nowhere/password"})
        message = self.refused("RELAIS_PASSWORD_FILE is not UTF-8", mode,
                               {"RELAIS_PASSWORD_FILE": self.file(b"twelve chars\xe9")})
        self.assertNotIn("0xe9", message)
        self.refused("RELAIS_PASSWORD or RELAIS_PASSWORD_FILE, not both", PASSWORD,
                     {"RELAIS_PASSWORD_FILE": self.file(b"twelve chars")})

    def test_session_length(self):
        self.assertEqual(Config.from_env({"RELAIS_SESSION": "8"}).session, 8 * 3600)  # harmless without a mode
        for value in ("0", "-1", "nan", "inf", "1e308", "a day"):
            self.refused("RELAIS_SESSION", PASSWORD, {"RELAIS_SESSION": value})

    def test_oidc_mode(self):
        config = Config.from_env({**OIDC, "RELAIS_OIDC_ALLOW": " Ana@Corp.fr, @Filiale.example ,",
                                  "RELAIS_OIDC_GROUPS": "Relais Users, 0f1e-22"})
        self.assertEqual((config.auth, config.session, config.url), ("oidc", 12 * 3600, "https://relais.corp.fr"))
        self.assertEqual((config.oidc_issuer, config.oidc_client_id, config.oidc_client_secret),
                         ("https://sso.corp.fr/realms/main", "relais", "s3cret of the tests"))
        self.assertEqual(config.oidc_allow, {"ana@corp.fr", "@filiale.example"})
        self.assertEqual(config.oidc_groups, {"Relais Users", "0f1e-22"})
        self.assertIn("relais.corp.fr", config.host_names)
        self.assertNotIn("s3cret", repr(config))
        secret = {"RELAIS_OIDC_CLIENT_SECRET": "", "RELAIS_OIDC_CLIENT_SECRET_FILE": self.file(b"from a file\n")}
        self.assertEqual(Config.from_env({**OIDC, **secret}).oidc_client_secret, "from a file")

    def test_oidc_needs_its_settings(self):
        for name in ("RELAIS_URL", "RELAIS_OIDC_ISSUER", "RELAIS_OIDC_CLIENT_ID", "RELAIS_OIDC_CLIENT_SECRET"):
            self.refused(f"{name} is required", OIDC, {name: ""})
        self.refused("RELAIS_OIDC_CLIENT_SECRET or RELAIS_OIDC_CLIENT_SECRET_FILE, not both", OIDC,
                     {"RELAIS_OIDC_CLIENT_SECRET_FILE": "/run/secrets/oidc"})
        self.refused("RELAIS_OIDC_CLIENT_SECRET is required", OIDC,
                     {"RELAIS_OIDC_CLIENT_SECRET": "", "RELAIS_OIDC_CLIENT_SECRET_FILE": self.file(b"\n")})

    def test_public_address(self):
        for value, url in (("https://Relais.Corp.fr:8443/", "https://relais.corp.fr:8443"),
                           ("http://localhost:8080", "http://localhost:8080"), ("http://[::1]:789", "http://[::1]:789")):
            self.assertEqual(Config.from_env({**OIDC, "RELAIS_URL": value}).url, url)
        for value in ("relais.corp.fr", "http://relais.corp.fr", "https://", "https://relais.corp.fr/app",
                      "https://relais.corp.fr//", "https://relais.corp.fr?x", "https://relais.corp.fr#x",
                      "https://ana@relais.corp.fr", "https://relais.corp.fr:99999", "https://relais.corp.fr:0",
                      "https://relais.corp.fr:", "https://relais .corp.fr", "https://réseau.fr", "ftp://localhost",
                      "https://[::1"):
            self.refused("RELAIS_URL must be", OIDC, {"RELAIS_URL": value})
        for mode in ({}, PASSWORD):  # only the provider needs it
            self.refused("RELAIS_URL needs RELAIS_AUTH=oidc", mode, {"RELAIS_URL": "https://relais.corp.fr"})

    def test_issuer_address(self):
        self.assertEqual(Config.from_env({**OIDC, "RELAIS_OIDC_ISSUER": "http://localhost:8080/realms/x/"}).oidc_issuer,
                         "http://localhost:8080/realms/x/")  # compared exactly with the provider's: kept as typed
        for value in ("http://sso.corp.fr", "sso.corp.fr", "https://sso.corp.fr/?a=b", "https://sso.corp.fr/#a",
                      "https://ana@sso.corp.fr", "https://sso.corp.fr:port", "https:///realms"):
            self.refused("RELAIS_OIDC_ISSUER must be", OIDC, {"RELAIS_OIDC_ISSUER": value})

    def test_issuers_that_let_anyone_in(self):
        for tenant in ("common/v2.0", "organizations/v2.0", "Consumers/v2.0", "/common", "",
                       "9188040d-6c67-4c5b-b112-36a304b66dad/v2.0"):
            self.refused("your own tenant", OIDC, {"RELAIS_OIDC_ISSUER": ENTRA + tenant,
                                                   "RELAIS_OIDC_ALLOW": "@corp.fr"})
        own = ENTRA + "11111111-2222-3333-4444-555555555555/v2.0"
        self.assertEqual(Config.from_env({**OIDC, "RELAIS_OIDC_ISSUER": own}).oidc_issuer, own)
        google = {"RELAIS_OIDC_ISSUER": "https://accounts.google.com"}
        self.refused("RELAIS_OIDC_ALLOW is required with Google", OIDC, google)
        self.refused("RELAIS_OIDC_ALLOW is required with Google", OIDC, google, {"RELAIS_OIDC_GROUPS": "staff"})
        self.assertEqual(Config.from_env({**OIDC, **google, "RELAIS_OIDC_ALLOW": "@corp.fr"}).oidc_allow, {"@corp.fr"})

    def test_lists(self):
        for value in ("corp.fr", "@", "ana@", "*@corp.fr", "ana@@corp.fr", "ana@corp.fr bob@corp.fr", "@corp..fr"):
            self.refused("RELAIS_OIDC_ALLOW takes", OIDC, {"RELAIS_OIDC_ALLOW": value})
        for name in ("RELAIS_OIDC_ALLOW", "RELAIS_OIDC_GROUPS"):  # an empty list would let every account in
            self.refused(f"{name} holds no name", OIDC, {name: " , "})

    def test_variables_of_another_mode(self):
        """A password set without the mode that asks for it would protect nothing."""
        self.refused("RELAIS_AUTH must be one of: none, password, oidc", {"RELAIS_AUTH": "ldap"})
        for name in PASSWORD_VARIABLES:
            self.refused(f"{name} needs RELAIS_AUTH=password, not none", {name: "twelve chars"})
            self.refused(f"{name} needs RELAIS_AUTH=password, not oidc", OIDC, {name: "twelve chars"})
        for name in OIDC_VARIABLES:
            self.refused(f"{name} needs RELAIS_AUTH=oidc, not none", {name: "x"})
            self.refused(f"{name} needs RELAIS_AUTH=oidc, not password", PASSWORD, {name: "x"})
        self.refused("RELAIS_OIDC_ALLOWED is not a setting", OIDC, {"RELAIS_OIDC_ALLOWED": "@corp.fr"})


if __name__ == "__main__":
    unittest.main()
