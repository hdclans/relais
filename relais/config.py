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
    RELAIS_LANG        interface language, "fr" or "en" (default: fr)
    RELAIS_TLS_CERT    PEM certificate (chain): serve HTTPS instead of HTTP (default: unset)
    RELAIS_TLS_KEY     PEM private key, when it is not in RELAIS_TLS_CERT
    RELAIS_TOKEN       optional shared token for scripts and command-line tools, at least
                       MIN_TOKEN characters, sent as "Authorization: Bearer <token>" (default: unset)
"""

from __future__ import annotations

import ipaddress
import os
import socket
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # install folder: web/, locales/, data/
WEB = ROOT / "web"
LOCALES = ROOT / "locales"
MB = 1024 * 1024
LANGUAGES = ("fr", "en")
MIN_TOKEN = 16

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


@dataclass(frozen=True)
class Config:
    host: str = "0.0.0.0"
    port: int = 789
    data: Path = ROOT / "data"
    max_upload: int = 200 * MB
    max_storage: int = 2048 * MB
    ttl: float = 168 * 3600.0  # seconds, 0 = never
    allowed_networks: tuple | None = field(default_factory=lambda: parse_networks("private"))
    host_names: frozenset = field(default_factory=known_host_names)
    lang: str = "fr"
    tls_cert: str | None = None
    tls_key: str | None = None
    token: str | None = field(default=None, repr=False)  # never printed with the config

    @classmethod
    def from_env(cls, env=None):
        """Read RELAIS_* variables; raises ConfigError with a message naming the variable."""
        env = os.environ if env is None else env

        def number(name, default, kind=int):
            raw = env.get(name, default)
            try:
                value = kind(raw)
            except ValueError:
                raise ConfigError(f"{name} must be a number, not {raw!r}") from None
            if value < 0:
                raise ConfigError(f"{name} must not be negative")
            return value

        lang = env.get("RELAIS_LANG", "fr").strip().lower()
        if lang not in LANGUAGES:
            raise ConfigError(f"RELAIS_LANG must be one of: {', '.join(LANGUAGES)}")
        port = number("RELAIS_PORT", "789")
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
        return cls(
            host=env.get("RELAIS_HOST", "0.0.0.0"),
            port=port,
            data=Path(env.get("RELAIS_DIR") or ROOT / "data"),
            max_upload=number("RELAIS_MAX_UPLOAD", "200") * MB,
            max_storage=number("RELAIS_MAX_STORAGE", "2048") * MB,
            ttl=number("RELAIS_TTL", "168", float) * 3600,
            allowed_networks=networks,
            host_names=known_host_names(env.get("RELAIS_HOSTS", "")),
            lang=lang,
            tls_cert=env.get("RELAIS_TLS_CERT") or None,
            tls_key=env.get("RELAIS_TLS_KEY") or None,
            token=token,
        )
