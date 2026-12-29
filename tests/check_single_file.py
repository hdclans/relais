"""Start TeamPaste from its single file, as someone who has just downloaded it, and use it:

    python3 tests/check_single_file.py dist/teampaste.pyz
    python tests/check_single_file.py dist/teampaste.exe

Used by the package jobs of the CI and by test_bundle.py.
"""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

TOKEN = "token-of-the-check"
WAIT = 60  # seconds: teampaste.exe unpacks itself first, under the eye of an antivirus


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def ask(url, body=None):
    request = urllib.request.Request(url, data=body, headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(request, timeout=10) as reply:
        return reply.read()


def wait_for(url, process):
    end = time.monotonic() + WAIT
    while time.monotonic() < end:
        if process.poll() is not None:
            raise AssertionError(f"stopped at once: {process.stdout.read()}")
        try:
            return ask(url)
        except OSError:
            time.sleep(0.2)
    raise AssertionError(f"no answer after {WAIT} s")


def check(file):
    """Copy the file alone into an empty folder, start it there without any setting but a port, use it, stop it."""
    folder = Path(tempfile.mkdtemp(prefix="teampaste-single-"))
    alone = folder / Path(file).name
    shutil.copy(file, alone)
    port = free_port()
    env = {name: value for name, value in os.environ.items() if not name.startswith("TEAMPASTE_")}
    env.update(TEAMPASTE_PORT=str(port), TEAMPASTE_HOST="127.0.0.1", TEAMPASTE_TOKEN=TOKEN)
    command = [sys.executable, str(alone)] if alone.suffix == ".pyz" else [str(alone)]
    process = subprocess.Popen(command, cwd=tempfile.gettempdir(), env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    site = f"http://127.0.0.1:{port}"
    try:
        assert b"<title>TeamPaste" in wait_for(site + "/", process)
        assert len(ask(site + "/static/app.js")) > 100_000
        ask(site + "/clip", "écho à tous".encode())
        assert ask(site + "/raw").decode().strip() == "écho à tous"
        ask(site + "/up?name=note.txt", b"a file")
        assert ask(site + "/f/note.txt") == b"a file"
        assert (folder / "teampaste-data" / "files" / "note.txt").is_file(), "the data must stand next to the file"
    finally:
        if os.name == "nt":  # teampaste.exe runs in a child of the process started
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)  # noqa: S607
        else:
            process.terminate()
        output = process.communicate(timeout=20)[0]
        shutil.rmtree(folder, ignore_errors=True)
    assert f"http://localhost:{port}" in output, output
    return output


if __name__ == "__main__":
    print(check(sys.argv[1]))
