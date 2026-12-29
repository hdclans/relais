"""Start TeamPaste: `python3 -m teampaste`, teampaste.pyz or teampaste.exe."""

import contextlib
import os
import socket
import sys
import threading
import webbrowser
from dataclasses import replace

from . import __version__
from .assets import single_file
from .config import Config, ConfigError, renamed
from .server import Server

FREE_PORT = 8789  # open to every user, unlike 789 on Linux


def open_server(config):
    """The server on its port. The single file is tried without root: with no port asked for, it takes
    FREE_PORT when the system refuses the usual one. An installed service never moves in silence."""
    try:
        return Server(config)
    except PermissionError:
        if config.port >= 1024:
            raise
        if single_file() is None or renamed(os.environ).get("TEAMPASTE_PORT"):
            sys.exit(f"cannot start: port {config.port} needs root here; "
                     f"set TEAMPASTE_PORT, for example to {FREE_PORT}")
        return Server(replace(config, port=FREE_PORT))


def lan_address():
    """The address other computers reach this one at, or None. Nothing is sent: connecting a UDP socket
    only picks the network interface."""
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # an address reserved for documentation
        return probe.getsockname()[0]
    return None


def welcome(server):
    """For someone who has just launched the single file: what to open, here and elsewhere."""
    scheme, port = "https" if server.tls else "http", server.server_address[1]
    address = lan_address() if server.config.host == "0.0.0.0" else None
    print(f"On this computer:  {scheme}://localhost:{port}", flush=True)
    if address:
        print(f"On the others:     {scheme}://{address}:{port}", flush=True)
    print("Close this window or press Ctrl+C to stop.", flush=True)
    if os.name == "nt" and sys.stdin and sys.stdin.isatty():
        webbrowser.open(f"{scheme}://localhost:{port}")


def main():
    try:
        config = Config.from_env()
        os.umask(0o077)  # shared data stays readable by the service only
        server = open_server(config)
    except ConfigError as err:
        sys.exit(str(err))
    except OSError as err:
        sys.exit(f"cannot start: {err}")
    server.maintain()
    threading.Thread(target=server.maintain_forever, daemon=True).start()
    print(f"TeamPaste {__version__} listening on {server.url} (data: {config.data})", flush=True)
    if config.token and not server.tls:
        print("warning: the token travels in clear over HTTP; set TEAMPASTE_TLS_CERT and TEAMPASTE_TLS_KEY", flush=True)
    if config.auth == "oidc" and not (config.oidc_allow or config.oidc_groups):
        print(f"every account that {config.oidc_issuer} signs in has access; "
              "TEAMPASTE_OIDC_ALLOW and TEAMPASTE_OIDC_GROUPS narrow it", flush=True)
    if single_file():
        welcome(server)
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()


if __name__ == "__main__":
    main()
