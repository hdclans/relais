"""Reading TEAMPASTE_* variables."""

import ipaddress
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts the project on sys.path)

from teampaste.config import MB, ROOT, Config, ConfigError

HTTPS = {"TEAMPASTE_TLS_CERT": "teampaste.crt"}  # every sign-in mode needs it
PASSWORD = {**HTTPS, "TEAMPASTE_AUTH": "password", "TEAMPASTE_PASSWORD": "Réseau du 3e"}
OIDC = {
    **HTTPS,
    "TEAMPASTE_AUTH": "oidc", "TEAMPASTE_URL": "https://teampaste.corp.fr", "TEAMPASTE_OIDC_ISSUER": "https://sso.corp.fr/realms/main",
    "TEAMPASTE_OIDC_CLIENT_ID": "teampaste", "TEAMPASTE_OIDC_CLIENT_SECRET": "s3cret of the tests",
}
ENTRA = "https://login.microsoftonline.com/"
PASSWORD_VARIABLES = ("TEAMPASTE_PASSWORD", "TEAMPASTE_PASSWORD_FILE")
OIDC_VARIABLES = (
    "TEAMPASTE_URL", "TEAMPASTE_OIDC_ISSUER", "TEAMPASTE_OIDC_CLIENT_ID", "TEAMPASTE_OIDC_CLIENT_SECRET",
    "TEAMPASTE_OIDC_CLIENT_SECRET_FILE", "TEAMPASTE_OIDC_ALLOW", "TEAMPASTE_OIDC_GROUPS",
)



class ConfigTest(unittest.TestCase):
    def test_former_names(self):
        """An install of 1.1.0 stays as protected as it was."""
        former = {name.replace("TEAMPASTE_", "RELAIS_"): value for name, value in PASSWORD.items()}
        blank = {name: "" for name in PASSWORD}  # as Compose passes what is not set
        for env in (former, {**blank, **former}, {**PASSWORD, **former}):
            config = Config.from_env(env)
            self.assertEqual((config.auth, config.password), ("password", PASSWORD["TEAMPASTE_PASSWORD"]))
        with self.assertRaisesRegex(ConfigError, "RELAIS_AUTH and TEAMPASTE_AUTH say different things"):
            Config.from_env({**former, "TEAMPASTE_AUTH": "none"})
        with self.assertRaisesRegex(ConfigError, "TEAMPASTE_OIDC_ALOW is not a setting"):
            Config.from_env({"RELAIS_OIDC_ALOW": "x"})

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
            "TEAMPASTE_HOST": "127.0.0.1", "TEAMPASTE_PORT": "8080", "TEAMPASTE_DIR": "/srv/teampaste",
            "TEAMPASTE_MAX_UPLOAD": "10", "TEAMPASTE_MAX_STORAGE": "100", "TEAMPASTE_TTL": "0.5",
            "TEAMPASTE_ALLOW": "10.0.10.0/24, 10.8.0.1", "TEAMPASTE_HOSTS": "TeamPaste.Example.lan., other",
            "TEAMPASTE_LANG": " EN ", "TEAMPASTE_TLS_CERT": "/etc/c.pem", "TEAMPASTE_TLS_KEY": "",
        })
        self.assertEqual((config.host, config.port, config.data), ("127.0.0.1", 8080, Path("/srv/teampaste")))
        self.assertEqual((config.max_upload, config.max_storage, config.ttl), (10 * MB, 100 * MB, 1800))
        self.assertEqual(config.allowed_networks, (ipaddress.ip_network("10.0.10.0/24"),
                                                   ipaddress.ip_network("10.8.0.1/32")))
        self.assertTrue({"teampaste.example.lan", "other", "localhost"} <= config.host_names)
        self.assertEqual((config.lang, config.tls_cert, config.tls_key), ("en", "/etc/c.pem", None))
        self.assertIsNone(Config.from_env({"TEAMPASTE_ALLOW": "any"}).allowed_networks)
        config = Config.from_env({"TEAMPASTE_TOKEN": " 0123456789abcdef "})
        self.assertEqual(config.token, "0123456789abcdef")
        self.assertNotIn("0123456789abcdef", repr(config))

    def test_errors_name_the_variable(self):
        for env, message in (
            ({"TEAMPASTE_PORT": "abc"}, "TEAMPASTE_PORT must be a number"),
            ({"TEAMPASTE_PORT": "70000"}, "TEAMPASTE_PORT must be between"),
            ({"TEAMPASTE_MAX_UPLOAD": "-1"}, "TEAMPASTE_MAX_UPLOAD must not be negative"),
            ({"TEAMPASTE_TTL": "soon"}, "TEAMPASTE_TTL must be a number"),
            ({"TEAMPASTE_ALLOW": "10.0.0.300/8"}, "TEAMPASTE_ALLOW"),
            ({"TEAMPASTE_LANG": "de"}, "TEAMPASTE_LANG must be one of: auto, fr, en"),
            ({"TEAMPASTE_TOKEN": "short"}, "TEAMPASTE_TOKEN must be at least 16"),
            ({"TEAMPASTE_TOKEN": "0123456789 abcdef"}, "TEAMPASTE_TOKEN"),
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
        with tempfile.NamedTemporaryFile(prefix="teampaste-secret-", delete=False) as out:
            out.write(data)
        self.addCleanup(Path(out.name).unlink)
        return out.name

    def test_empty_values_count_as_unset(self):
        """Compose passes every variable, most of them empty: the server stays as open as in 1.0.0."""
        plain, empty = Config.from_env({}), Config.from_env(
            {name: " " for name in ("TEAMPASTE_AUTH", "TEAMPASTE_SESSION", *PASSWORD_VARIABLES, *OIDC_VARIABLES)})
        self.assertEqual(plain, empty)
        self.assertEqual((plain.auth, plain.url, plain.password, plain.oidc_issuer), ("none", None, None, None))
        self.assertEqual(plain.oidc_allow | plain.oidc_groups, frozenset())

    def test_password_mode(self):
        config = Config.from_env({**PASSWORD, "TEAMPASTE_AUTH": " Password "})
        self.assertEqual((config.auth, config.password, config.session), ("password", "Réseau du 3e", 720 * 3600))
        self.assertNotIn("Réseau", repr(config))
        self.assertEqual(Config.from_env({**PASSWORD, "TEAMPASTE_SESSION": "0.5"}).session, 1800)

    def test_sign_in_needs_https(self):
        for mode in (PASSWORD, OIDC):
            for host in ({}, {"TEAMPASTE_HOST": ""}, {"TEAMPASTE_HOST": "192.168.1.10"}, {"TEAMPASTE_HOST": "::"}):
                message = self.refused("needs HTTPS", mode, host, {"TEAMPASTE_TLS_CERT": ""})
                self.assertNotIn("Réseau", message)
            for host in ("127.0.0.1", "::1", "localhost"):  # nothing leaves the machine
                self.assertIsNone(Config.from_env({**mode, "TEAMPASTE_TLS_CERT": "", "TEAMPASTE_HOST": host}).tls_cert)
        self.assertEqual(Config.from_env({"TEAMPASTE_TOKEN": "token-of-the-tests"}).auth, "none")  # as in 1.0.0

    def test_password_file(self):
        """Only the final newline goes: the spaces belong to the password."""
        for data, password in ((b" twelve chars \n", " twelve chars "), (b"twelve chars\r\n", "twelve chars"),
                               ("Réseau du 3e".encode(), "Réseau du 3e")):
            config = Config.from_env({**HTTPS, "TEAMPASTE_AUTH": "password",
                                      "TEAMPASTE_PASSWORD_FILE": self.file(data)})
            self.assertEqual(config.password, password)

    def test_bad_passwords(self):
        mode = {"TEAMPASTE_AUTH": "password"}
        self.refused("TEAMPASTE_PASSWORD must be at least 10", mode)
        self.refused("TEAMPASTE_PASSWORD must be at least 10", mode, {"TEAMPASTE_PASSWORD": "123456789"})
        self.refused("TEAMPASTE_PASSWORD must be at least 10", mode, {"TEAMPASTE_PASSWORD": "short" + " " * 9})
        self.refused("at most 1024 bytes", mode, {"TEAMPASTE_PASSWORD": "é" * 513})
        self.refused("TEAMPASTE_PASSWORD must be one line", mode,
                     {"TEAMPASTE_PASSWORD_FILE": self.file(b"twelve chars\n\n")})
        self.refused("TEAMPASTE_PASSWORD_FILE", mode, {"TEAMPASTE_PASSWORD_FILE": self.file(b"")})
        self.refused("TEAMPASTE_PASSWORD_FILE: .*No such file", mode, {"TEAMPASTE_PASSWORD_FILE": "/nowhere/password"})
        message = self.refused("TEAMPASTE_PASSWORD_FILE is not UTF-8", mode,
                               {"TEAMPASTE_PASSWORD_FILE": self.file(b"twelve chars\xe9")})
        self.assertNotIn("0xe9", message)
        self.refused("TEAMPASTE_PASSWORD or TEAMPASTE_PASSWORD_FILE, not both", PASSWORD,
                     {"TEAMPASTE_PASSWORD_FILE": self.file(b"twelve chars")})

    def test_session_length(self):
        self.assertEqual(Config.from_env({"TEAMPASTE_SESSION": "8"}).session, 8 * 3600)  # harmless without a mode
        for value in ("0", "-1", "nan", "inf", "1e308", "a day"):
            self.refused("TEAMPASTE_SESSION", PASSWORD, {"TEAMPASTE_SESSION": value})

    def test_oidc_mode(self):
        config = Config.from_env({**OIDC, "TEAMPASTE_OIDC_ALLOW": " Ana@Corp.fr, @Filiale.example ,",
                                  "TEAMPASTE_OIDC_GROUPS": "TeamPaste Users, 0f1e-22"})
        self.assertEqual((config.auth, config.session, config.url), ("oidc", 12 * 3600, "https://teampaste.corp.fr"))
        self.assertEqual((config.oidc_issuer, config.oidc_client_id, config.oidc_client_secret),
                         ("https://sso.corp.fr/realms/main", "teampaste", "s3cret of the tests"))
        self.assertEqual(config.oidc_allow, {"ana@corp.fr", "@filiale.example"})
        self.assertEqual(config.oidc_groups, {"TeamPaste Users", "0f1e-22"})
        self.assertIn("teampaste.corp.fr", config.host_names)
        self.assertNotIn("s3cret", repr(config))
        secret = {"TEAMPASTE_OIDC_CLIENT_SECRET": "", "TEAMPASTE_OIDC_CLIENT_SECRET_FILE": self.file(b"from a file\n")}
        self.assertEqual(Config.from_env({**OIDC, **secret}).oidc_client_secret, "from a file")

    def test_oidc_needs_its_settings(self):
        for name in ("TEAMPASTE_URL", "TEAMPASTE_OIDC_ISSUER", "TEAMPASTE_OIDC_CLIENT_ID",
                     "TEAMPASTE_OIDC_CLIENT_SECRET"):
            self.refused(f"{name} is required", OIDC, {name: ""})
        self.refused("TEAMPASTE_OIDC_CLIENT_SECRET or TEAMPASTE_OIDC_CLIENT_SECRET_FILE, not both", OIDC,
                     {"TEAMPASTE_OIDC_CLIENT_SECRET_FILE": "/run/secrets/oidc"})
        self.refused("TEAMPASTE_OIDC_CLIENT_SECRET is required", OIDC,
                     {"TEAMPASTE_OIDC_CLIENT_SECRET": "", "TEAMPASTE_OIDC_CLIENT_SECRET_FILE": self.file(b"\n")})

    def test_public_address(self):
        for value, url in (("https://TeamPaste.Corp.fr:8443/", "https://teampaste.corp.fr:8443"),
                           ("http://localhost:8080", "http://localhost:8080"), ("http://[::1]:789", "http://[::1]:789")):
            self.assertEqual(Config.from_env({**OIDC, "TEAMPASTE_URL": value}).url, url)
        for value in ("teampaste.corp.fr", "http://teampaste.corp.fr", "https://", "https://teampaste.corp.fr/app",
                      "https://teampaste.corp.fr//", "https://teampaste.corp.fr?x", "https://teampaste.corp.fr#x",
                      "https://ana@teampaste.corp.fr", "https://teampaste.corp.fr:99999", "https://teampaste.corp.fr:0",
                      "https://teampaste.corp.fr:", "https://teampaste .corp.fr", "https://réseau.fr", "ftp://localhost",
                      "https://[::1"):
            self.refused("TEAMPASTE_URL must be", OIDC, {"TEAMPASTE_URL": value})
        for mode in ({}, PASSWORD):  # only the provider needs it
            self.refused("TEAMPASTE_URL needs TEAMPASTE_AUTH=oidc", mode, {"TEAMPASTE_URL": "https://teampaste.corp.fr"})

    def test_issuer_address(self):
        self.assertEqual(Config.from_env({**OIDC, "TEAMPASTE_OIDC_ISSUER": "http://localhost:8080/realms/x/"}).oidc_issuer,
                         "http://localhost:8080/realms/x/")  # compared exactly with the provider's: kept as typed
        for value in ("http://sso.corp.fr", "sso.corp.fr", "https://sso.corp.fr/?a=b", "https://sso.corp.fr/#a",
                      "https://ana@sso.corp.fr", "https://sso.corp.fr:port", "https:///realms"):
            self.refused("TEAMPASTE_OIDC_ISSUER must be", OIDC, {"TEAMPASTE_OIDC_ISSUER": value})

    def test_issuers_that_let_anyone_in(self):
        for tenant in ("common/v2.0", "organizations/v2.0", "Consumers/v2.0", "/common", "",
                       "9188040d-6c67-4c5b-b112-36a304b66dad/v2.0"):
            self.refused("your own tenant", OIDC, {"TEAMPASTE_OIDC_ISSUER": ENTRA + tenant,
                                                   "TEAMPASTE_OIDC_ALLOW": "@corp.fr"})
        own = ENTRA + "11111111-2222-3333-4444-555555555555/v2.0"
        self.assertEqual(Config.from_env({**OIDC, "TEAMPASTE_OIDC_ISSUER": own}).oidc_issuer, own)
        google = {"TEAMPASTE_OIDC_ISSUER": "https://accounts.google.com"}
        self.refused("TEAMPASTE_OIDC_ALLOW is required with Google", OIDC, google)
        self.refused("TEAMPASTE_OIDC_ALLOW is required with Google", OIDC, google, {"TEAMPASTE_OIDC_GROUPS": "staff"})
        allowed = Config.from_env({**OIDC, **google, "TEAMPASTE_OIDC_ALLOW": "@corp.fr"}).oidc_allow
        self.assertEqual(allowed, {"@corp.fr"})

    def test_lists(self):
        for value in ("corp.fr", "@", "ana@", "*@corp.fr", "ana@@corp.fr", "ana@corp.fr bob@corp.fr", "@corp..fr"):
            self.refused("TEAMPASTE_OIDC_ALLOW takes", OIDC, {"TEAMPASTE_OIDC_ALLOW": value})
        for name in ("TEAMPASTE_OIDC_ALLOW", "TEAMPASTE_OIDC_GROUPS"):  # an empty list would let every account in
            self.refused(f"{name} holds no name", OIDC, {name: " , "})

    def test_variables_of_another_mode(self):
        """A password set without the mode that asks for it would protect nothing."""
        self.refused("TEAMPASTE_AUTH must be one of: none, password, oidc", {"TEAMPASTE_AUTH": "ldap"})
        for name in PASSWORD_VARIABLES:
            self.refused(f"{name} needs TEAMPASTE_AUTH=password, not none", {name: "twelve chars"})
            self.refused(f"{name} needs TEAMPASTE_AUTH=password, not oidc", OIDC, {name: "twelve chars"})
        for name in OIDC_VARIABLES:
            self.refused(f"{name} needs TEAMPASTE_AUTH=oidc, not none", {name: "x"})
            self.refused(f"{name} needs TEAMPASTE_AUTH=oidc, not password", PASSWORD, {name: "x"})
        self.refused("TEAMPASTE_OIDC_ALLOWED is not a setting", OIDC, {"TEAMPASTE_OIDC_ALLOWED": "@corp.fr"})


if __name__ == "__main__":
    unittest.main()
