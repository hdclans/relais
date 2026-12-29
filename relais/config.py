"""Settings, read once at start from environment variables.

    RELAIS_HOST        address to bind (default: 0.0.0.0)
    RELAIS_PORT        port to listen on (default: 789)
    RELAIS_DIR         data directory (default: ./data in the install folder)
    RELAIS_MAX_UPLOAD  maximum size of one file, in MB (default: 200)
    RELAIS_MAX_STORAGE maximum size of all files together, in MB (default: 2048)
    RELAIS_TTL         hours before commands and files expire, 0 = never (default: 168)
    RELAIS_ALLOW       client networks allowed, comma-separated CIDRs,
                       "private" for LAN/VPN ranges or "any" (default: private)
    RELAIS_HOSTS       extra host names the UI is reached by, comma-separated
                       (IP addresses, localhost and this machine's name always work)
    RELAIS_LANG        interface language, "fr", "en", or "auto": the browser's, with a switch (default: auto)
    RELAIS_TLS_CERT    PEM certificate (chain): serve HTTPS instead of HTTP (default: unset)
    RELAIS_TLS_KEY     PEM private key, when it is not in RELAIS_TLS_CERT
    RELAIS_TOKEN       optional shared token for scripts and command-line tools, at least
                       MIN_TOKEN characters, sent as "Authorization: Bearer <token>" (default: unset)

Signing in (docs/specs/authentication.md), over HTTPS only; an empty value counts as unset:

    RELAIS_AUTH                "none", "password" or "oidc" (default: none)
    RELAIS_SESSION             hours before signing in again (default: 720 with password, 12 with oidc)
    RELAIS_PASSWORD            the shared password, MIN_PASSWORD characters or more
    RELAIS_URL                 address typed in browsers with oidc, such as https://relais.example.com
    RELAIS_OIDC_ISSUER         issuer address of the OpenID Connect provider
    RELAIS_OIDC_CLIENT_ID      Relais as registered at the provider
    RELAIS_OIDC_CLIENT_SECRET  and its secret
    RELAIS_OIDC_ALLOW          accounts let in, comma-separated: addresses (ana@example.com) and domains
                               (@example.com)
    RELAIS_OIDC_GROUPS         groups or roles let in, comma-separated (default: every account of the
                               provider, when RELAIS_OIDC_ALLOW is unset too)

RELAIS_PASSWORD_FILE and RELAIS_OIDC_CLIENT_SECRET_FILE name a file that holds the value instead.
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from .assets import ROOT, single_file
from .oidc import ENTRA_HOSTS, GOOGLE_HOST, is_loopback, is_safe

MB = 1024 * 1024
LANGUAGES = ("fr", "en")  # the first one for browsers that ask for neither
MIN_TOKEN = 16
MIN_PASSWORD = 10    # characters
MAX_PASSWORD = 1024  # bytes, also the largest body /auth/password reads
SESSION_HOURS = {"none": 720, "password": 720, "oidc": 12}  # default of RELAIS_SESSION in each RELAIS_AUTH mode
AUTH_VARIABLES = {   # variables that mean nothing in the other modes
    "password": ("RELAIS_PASSWORD", "RELAIS_PASSWORD_FILE"),
    "oidc": ("RELAIS_URL", "RELAIS_OIDC_ISSUER", "RELAIS_OIDC_CLIENT_ID",
             "RELAIS_OIDC_CLIENT_SECRET", "RELAIS_OIDC_CLIENT_SECRET_FILE", "RELAIS_OIDC_ALLOW", "RELAIS_OIDC_GROUPS"),
}
# Entra ID tenants any Microsoft account belongs to; the last one is the real name of "consumers".
SHARED_TENANTS = ("common", "organizations", "consumers", "9188040d-6c67-4c5b-b112-36a304b66dad")

PRIVATE_NETWORKS = (
    "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16",
    "100.64.0.0/10",  # carrier-grade NAT, used by VPNs such as Tailscale
    "::1/128", "fc00::/7", "fe80::/10",
)


class ConfigError(ValueError):
    """A RELAIS_* variable holds a value Relais cannot use."""


def parse_networks(value):
    """Allowed client networks; None means any address."""
    value = value.strip()
    if value.lower() == "any":
        return None
    items = PRIVATE_NETWORKS if value.lower() == "private" else value.split(",")
    return tuple(ipaddress.ip_network(item.strip(), strict=False) for item in items if item.strip())


def known_host_names(extra=""):
    """Host names the UI may be reached by: this machine's names plus `extra` (comma-separated)."""
    names = {"localhost", socket.gethostname(), socket.getfqdn()}
    names |= {name + ".local" for name in list(names)}
    names |= set(extra.split(","))
    return frozenset(name.strip().lower().rstrip(".") for name in names if name.strip())


def number(env, name, default, kind=int):
    raw = env.get(name, default)
    try:
        value = kind(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number, not {raw!r}") from None
    if value < 0:
        raise ConfigError(f"{name} must not be negative")
    return value


def read_secret(env, name):
    """The value of `name`, or of the file `name`_FILE without its final newline; None when both are unset."""
    value, path = env.get(name) or None, env.get(name + "_FILE", "").strip()
    if not path:
        return value
    if value:
        raise ConfigError(f"set {name} or {name}_FILE, not both")
    try:
        return re.sub(r"\r?\n\Z", "", Path(path).read_bytes().decode())
    except OSError as err:
        raise ConfigError(f"{name}_FILE: {err}") from None
    except UnicodeDecodeError:  # its message quotes a byte of the secret
        raise ConfigError(f"{name}_FILE is not UTF-8 text") from None


def read_password(env):
    password = read_secret(env, "RELAIS_PASSWORD") or ""
    if len(password.strip()) < MIN_PASSWORD or len(password.encode("utf-8", "surrogateescape")) > MAX_PASSWORD:
        raise ConfigError(f"RELAIS_PASSWORD must be at least {MIN_PASSWORD} characters and at most {MAX_PASSWORD} "
                          "bytes with RELAIS_AUTH=password (or a file named by RELAIS_PASSWORD_FILE)")
    if any(c < " " or c == "\x7f" for c in password):  # nobody could type it
        raise ConfigError("RELAIS_PASSWORD must be one line without control characters")
    return password


def read_url(value):
    """RELAIS_URL as a browser shows it: lower case, no final "/"."""
    url = value.lower()[:-1] if value.endswith("/") else value.lower()
    if not (is_safe(url) and re.fullmatch(r"https?://(\[[0-9a-f:.]+\]|[a-z0-9._-]+)(:\d+)?", url) and valid_port(url)):
        raise ConfigError("RELAIS_URL must be the address typed in browsers and nothing after it, "
                          "in https (http only for localhost): https://relais.example.com")
    return url


def valid_port(url):
    try:
        return urllib.parse.urlsplit(url).port != 0
    except ValueError:
        return False


def read_list(env, name):
    """The items of a comma-separated list. A value without any is refused: it would let everyone in."""
    value = env.get(name, "").strip()
    items = frozenset(item.strip() for item in value.split(",") if item.strip())
    if value and not items:
        raise ConfigError(f"{name} holds no name")
    return items


def read_oidc(env):
    """The settings of the OpenID Connect provider, by Config field."""
    url, issuer, client_id = (env.get(name, "").strip() for name in (
        "RELAIS_URL", "RELAIS_OIDC_ISSUER", "RELAIS_OIDC_CLIENT_ID"))
    secret = (read_secret(env, "RELAIS_OIDC_CLIENT_SECRET") or "").strip()
    for name, value in (("RELAIS_OIDC_ISSUER", issuer), ("RELAIS_OIDC_CLIENT_ID", client_id),
                        ("RELAIS_OIDC_CLIENT_SECRET", secret), ("RELAIS_URL", url)):
        if not value:
            raise ConfigError(f"{name} is required with RELAIS_AUTH=oidc")
    if not is_safe(issuer) or "?" in issuer or "@" in issuer or not valid_port(issuer):
        raise ConfigError("RELAIS_OIDC_ISSUER must be the https address the provider gives as its issuer")
    allow = frozenset(item.lower() for item in read_list(env, "RELAIS_OIDC_ALLOW"))
    for item in allow:
        if not re.fullmatch(r"[^\s@*]*@[\w-]+(\.[\w-]+)*", item):
            raise ConfigError(f"RELAIS_OIDC_ALLOW takes addresses (ana@example.com) and domains (@example.com), "
                              f"not {item!r}")
    parts = urllib.parse.urlsplit(issuer)
    host, tenant = parts.hostname.rstrip("."), parts.path.strip("/").partition("/")[0].lower()
    if host in ENTRA_HOSTS and (not tenant or tenant in SHARED_TENANTS):
        raise ConfigError("RELAIS_OIDC_ISSUER must name your own tenant: this address lets any Microsoft account in")
    if host == GOOGLE_HOST and not allow:
        raise ConfigError("RELAIS_OIDC_ALLOW is required with Google, which signs in any Google account")
    return {"url": read_url(url), "oidc_issuer": issuer, "oidc_client_id": client_id, "oidc_client_secret": secret,
            "oidc_allow": allow, "oidc_groups": read_list(env, "RELAIS_OIDC_GROUPS")}


def read_auth(env):
    """The sign-in settings, by Config field. Whatever could leave the server more open than its
    administrator believes is refused, a variable of another mode or a misspelt one included."""
    mode = env.get("RELAIS_AUTH", "").strip().lower() or "none"
    if mode not in SESSION_HOURS:
        raise ConfigError(f"RELAIS_AUTH must be one of: {', '.join(SESSION_HOURS)}")
    for other, names in AUTH_VARIABLES.items():
        for name in names:
            if other != mode and env.get(name, "").strip():
                raise ConfigError(f"{name} needs RELAIS_AUTH={other}, not {mode}")
    for name in env:
        if name.startswith("RELAIS_OIDC_") and name not in AUTH_VARIABLES["oidc"] and env[name].strip():
            raise ConfigError(f"{name} is not a setting of Relais")
    hours = env.get("RELAIS_SESSION", "").strip() or SESSION_HOURS[mode]
    session = number({"RELAIS_SESSION": hours}, "RELAIS_SESSION", None, float) * 3600
    if not 0 < session < float("inf"):
        raise ConfigError("RELAIS_SESSION must be a number of hours above 0")
    settings = {"auth": mode, "session": session}
    if mode == "password":
        settings["password"] = read_password(env)
    elif mode == "oidc":
        settings.update(read_oidc(env))
    return settings


def default_data():
    """data/ in the install folder, relais-data/ next to the single file."""
    alone = single_file()
    return alone.with_name("relais-data") if alone else ROOT / "data"


@dataclass(frozen=True)
class Config:
    host: str = "0.0.0.0"
    port: int = 789
    data: Path = field(default_factory=default_data)
    max_upload: int = 200 * MB
    max_storage: int = 2048 * MB
    ttl: float = 168 * 3600.0  # seconds, 0 = never
    allowed_networks: tuple | None = field(default_factory=lambda: parse_networks("private"))
    host_names: frozenset = field(default_factory=known_host_names)
    lang: str = "auto"
    tls_cert: str | None = None
    tls_key: str | None = None
    token: str | None = field(default=None, repr=False)  # never printed with the config
    auth: str = "none"
    session: float = 720 * 3600.0  # seconds
    url: str | None = None
    password: str | None = field(default=None, repr=False)
    oidc_issuer: str | None = None
    oidc_client_id: str | None = None
    oidc_client_secret: str | None = field(default=None, repr=False)
    oidc_allow: frozenset = frozenset()
    oidc_groups: frozenset = frozenset()

    @classmethod
    def from_env(cls, env=None):
        """Read RELAIS_* variables; raises ConfigError with a message naming the variable."""
        env = os.environ if env is None else env

        lang = env.get("RELAIS_LANG", "auto").strip().lower()
        if lang not in ("auto", *LANGUAGES):
            raise ConfigError(f"RELAIS_LANG must be one of: auto, {', '.join(LANGUAGES)}")
        port = number(env, "RELAIS_PORT", "789")
        if not 0 < port < 65536:
            raise ConfigError("RELAIS_PORT must be between 1 and 65535")
        token = env.get("RELAIS_TOKEN", "").strip() or None
        if token is not None and (len(token) < MIN_TOKEN or not token.isprintable() or " " in token):
            raise ConfigError(f"RELAIS_TOKEN must be at least {MIN_TOKEN} characters, without spaces "
                              "(for example: openssl rand -hex 16)")
        try:
            networks = parse_networks(env.get("RELAIS_ALLOW", "private"))
        except ValueError as err:
            raise ConfigError(f"RELAIS_ALLOW: {err}") from None
        auth = read_auth(env)
        host, tls_cert = env.get("RELAIS_HOST", "0.0.0.0"), env.get("RELAIS_TLS_CERT") or None
        if auth["auth"] != "none" and not tls_cert and not is_loopback(host):
            raise ConfigError(f"RELAIS_AUTH={auth['auth']} needs HTTPS: set RELAIS_TLS_CERT and RELAIS_TLS_KEY "
                              "(see SECURITY.md). Over HTTP, passwords and sessions can be read on the network.")
        host_name = urllib.parse.urlsplit(auth.get("url", "")).hostname or ""
        return cls(
            host=host,
            port=port,
            data=Path(env.get("RELAIS_DIR") or default_data()),
            max_upload=number(env, "RELAIS_MAX_UPLOAD", "200") * MB,
            max_storage=number(env, "RELAIS_MAX_STORAGE", "2048") * MB,
            ttl=number(env, "RELAIS_TTL", "168", float) * 3600,
            allowed_networks=networks,
            host_names=known_host_names(f"{env.get('RELAIS_HOSTS', '')},{host_name}"),
            lang=lang,
            tls_cert=tls_cert,
            tls_key=env.get("RELAIS_TLS_KEY") or None,
            token=token,
            **auth,
        )
