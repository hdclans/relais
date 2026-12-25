"""Start Relais: `python3 -m relais`."""

import contextlib
import os
import sys
import threading

from . import __version__
from .config import Config, ConfigError
from .server import Server


def main():
    try:
        config = Config.from_env()
        os.umask(0o077)  # shared data stays readable by the service only
        server = Server(config)
    except ConfigError as err:
        sys.exit(str(err))
    except OSError as err:
        sys.exit(f"cannot start: {err}")
    server.maintain()
    threading.Thread(target=server.maintain_forever, daemon=True).start()
    print(f"Relais {__version__} listening on {server.url} (data: {config.data})", flush=True)
    if config.auth == "password" and not server.tls:
        print("warning: the password travels in clear over HTTP; set RELAIS_TLS_CERT and RELAIS_TLS_KEY", flush=True)
    if config.auth == "oidc" and not (config.oidc_allow or config.oidc_groups):
        print(f"every account that {config.oidc_issuer} signs in has access; "
              "RELAIS_OIDC_ALLOW and RELAIS_OIDC_GROUPS narrow it", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()


if __name__ == "__main__":
    main()
