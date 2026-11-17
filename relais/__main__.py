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
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()


if __name__ == "__main__":
    main()
