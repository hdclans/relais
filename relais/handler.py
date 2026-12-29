"""HTTP routes: the shared space, its live stream, and the list of the whole API.

    GET  /                    web UI, or the one-time browser check
    GET  /static/<path>       UI assets
    GET  /api                 {"clips": [...], "files": [...], "bin": [...], "limits": {...}} (newest first)
    GET  /events              the same state as a Server-Sent Events stream
    GET  /raw                 latest command as plain text
    GET  /f/<name>            download a shared file
    POST /clip                share the request body as a command
    POST /up?name=<name>      upload the request body as a file; replies with the stored name
    POST /del?clip=<id>       move one command to the bin (10 minutes); replies with its bin id
    POST /del?file=<name>     move one file to the bin; replies with its bin id
    POST /clear               move every command and file to the bin
    POST /undo                restore the whole bin
    POST /undo?deleted=<id>   restore one bin entry; a non-empty body replaces the command's text
    POST /purge?deleted=<id>  delete one bin entry for good
    POST /verify              {"challenge", "nonce"}: pass the browser check, sets the pass cookie
    POST /auth/password       sign in with the shared password as the body (RELAIS_AUTH=password)
    GET  /auth/login          leave for the sign-in provider (RELAIS_AUTH=oidc)
    GET  /auth/callback       come back from it, signed in or with the reason why not
    POST /auth/logout         end the session (both modes)

Every route except /, /static and /verify needs the pass cookie (relais.check), or, for scripts,
"Authorization: Bearer <RELAIS_TOKEN>" when a token is set.
When RELAIS_AUTH asks for it, a browser also needs a session (relais.auth): without one, / is the sign-in
page and every other route but /auth/... answers 401.
Every request goes through the shield (relais.shield) unless it comes from loopback.
"""

import os
import shutil
import urllib.parse
from http import HTTPStatus

from .config import WEB
from .connection import CHUNK
from .login import Login
from .storage import MAX_CLIP, Gone, StorageFull

# The whole of what /static serves: a name asked for is looked up here, never turned into a path.
STATIC = {path.relative_to(WEB / "static").as_posix(): path for path in (WEB / "static").rglob("*") if path.is_file()}
STREAM_RETRY_MS = 10000         # when streams are full, a page reloads the state this often
BUCKETS = {"/verify": "check", "/up": "upload", "/auth/password": "login"}  # rate limits of POST routes, else "write"

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}

# Shared files the page previews. Pictures cannot run anything; every other file, SVG included, goes
# out as plain bytes, and all of them as attachments: opening an address downloads, never displays.
PREVIEW_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
}


class Handler(Login):
    # -- GET ------------------------------------------------------------------

    def do_GET(self):
        path, query = self.route()
        if not self.gate(path, page=path == "/"):
            return
        if path == "/":
            self.send_page("index.html", {"auth": self.config.auth, "user": self.user})
        elif path.startswith("/static/"):
            self.send_static(path[len("/static/"):])
        elif path == "/api":
            self.send(self.store.state_json(), "application/json; charset=utf-8")
        elif path == "/events":
            self.stream_events()
        elif path == "/raw":
            self.send(self.store.latest())
        elif path.startswith("/f/"):
            self.send_file(self.store.file_path(path[3:]))
        elif not self.auth_route(path, query):
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))

    def send_static(self, name):
        """Assets are revalidated on every load: an unchanged one costs a 304, not its bytes."""
        target = STATIC.get(name)
        if target is None:
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))
            return
        st = target.stat()
        etag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.send_common_headers()
            self.end_headers()
            return
        ctype = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
        self.send(target.read_bytes(), ctype, cache="no-cache", headers=[("ETag", etag)])

    def send_file(self, target):
        try:
            f = target.open("rb")
        except (FileNotFoundError, IsADirectoryError):
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))
            return
        with f:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", PREVIEW_TYPES.get(target.suffix.lower(), "application/octet-stream"))
            self.send_header("Content-Length", str(os.fstat(f.fileno()).st_size))
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(target.name))
            self.send_header("Cache-Control", "no-store")
            self.send_common_headers()
            self.end_headers()
            shutil.copyfileobj(f, self.wfile, CHUNK)

    # -- live stream ----------------------------------------------------------

    def stream_events(self):
        """Push the full state on every change, with a heartbeat to detect dead clients."""
        slot = self.server.streams
        if not slot.acquire(blocking=False):
            self.send_state_once()
            return
        if self.shielded and not self.shield.acquire(self.address, "stream", self.shield.max_streams):
            slot.release()
            self.send_state_once()
            return
        try:
            self.push_events()
        finally:
            slot.release()
            if self.shielded:
                self.shield.release(self.address, "stream")

    def send_state_once(self):
        """Too many live pages: send the state once and let the browser come back later,
        so the page keeps working (more slowly) and actions keep their connections. The "once"
        event tells the page that the end of this stream is expected, not a lost server."""
        state = self.store.state_json()
        if self.session_over():
            self.refuse_session()
            return
        self.send(f"retry: {STREAM_RETRY_MS}\nevent: once\ndata: {state}\n\n", "text/event-stream; charset=utf-8")

    def push_events(self):
        """Until the client leaves or its session ends, which is checked before each event."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_common_headers()
        self.end_headers()
        seen = None
        try:
            self.wfile.write(b"retry: 2000\n\n")
            while True:
                current = self.store.wait_for_change(seen, timeout=20)
                event = b": ping\n\n"
                if current != seen:
                    seen = current
                    event = b"data: " + self.store.state_json().encode() + b"\n\n"
                if self.session_over():
                    return
                self.wfile.write(event)
                self.wfile.flush()
        except OSError:
            pass

    # -- POST -----------------------------------------------------------------

    def do_POST(self):
        path, query = self.route()
        if not self.gate(path):
            return
        if not self.accept_post(BUCKETS.get(path, "write")):
            return
        if path == "/up":
            self.receive_file(query.get("name", ["file"])[0])
            return
        if path == "/verify":
            self.verify()
            return
        if self.auth_route(path, query):
            return
        actions = {"/clip": self.add_clip, "/del": self.delete, "/clear": self.clear, "/undo": self.undo,
                   "/purge": self.purge}
        if path not in actions:
            self.fail(HTTPStatus.NOT_FOUND, self.t("not_found"))
            return
        body = self.read_body(MAX_CLIP)
        if body is None:
            return
        reply = actions[path](query, body)
        if isinstance(reply, tuple):
            self.fail(*reply)
        else:
            self.send(reply)

    def receive_file(self, name):
        """Stream an upload to disk, then publish it under a free name."""
        if self.headers.get("Content-Length") is None:
            self.fail(HTTPStatus.LENGTH_REQUIRED, self.t("length_required"))
            return
        length = self.content_length()
        if length is None:
            return
        store = self.store
        if length > store.max_upload:
            self.refuse_body(length, HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                             self.t("file_too_large", max=self.size(store.max_upload)))
            return
        try:
            store.reserve(length)
        except StorageFull as full:
            self.refuse_body(length, HTTPStatus.INSUFFICIENT_STORAGE,
                             self.t("storage_full", used=self.size(full.used), total=self.size(store.max_storage)))
            return
        tmp = store.incoming_path()
        target = None
        try:
            with tmp.open("wb") as out:
                remaining = length
                while remaining:
                    chunk = self.rfile.read(min(CHUNK, remaining))
                    if not chunk:
                        raise ConnectionError("upload interrupted")
                    out.write(chunk)
                    remaining -= len(chunk)
            target = store.publish(tmp, name, length)
        except (OSError, ConnectionError):  # client gone, disk full
            return
        finally:
            if target is None:  # whatever went wrong, nothing stays outside the quota
                tmp.unlink(missing_ok=True)
                store.release(length)
        self.log(f"upload {target.name!r} {self.server.languages.default.size(length)}")
        self.send(target.name)

    # Actions reply with a text, or with (status, message) when they are refused.

    def add_clip(self, query, body):
        if not body.strip():
            return HTTPStatus.BAD_REQUEST, self.t("empty_clip")
        self.store.add_clip(body.decode("utf-8", "replace"))
        self.log(f"clip {self.server.languages.default.size(len(body))}")
        return "ok"

    def delete(self, query, body):
        """?clip=<id> or ?file=<name>; replies with the undo id, empty when it was already gone."""
        if "clip" in query:
            self.log("delete clip")
            return self.store.delete_clip(query["clip"][0])
        if "file" in query:
            name = query["file"][0]
            self.log(f"delete file {self.store.file_path(name).name!r}")
            return self.store.delete_file(name)
        return HTTPStatus.BAD_REQUEST, self.t("bad_request")

    def clear(self, query, body):
        self.store.clear()
        self.log("clear")
        return "ok"

    def undo(self, query, body):
        """?deleted=<id> restores one entry, with the body as its new text when a command was
        edited; without an id the whole bin comes back."""
        if "deleted" not in query:
            try:
                restored = self.store.restore_all()
            except StorageFull:
                self.log("restore all: storage full")
                return HTTPStatus.INSUFFICIENT_STORAGE, self.t("storage_full_retry")
            self.log(f"restore all ({restored})")
            return "ok" if restored else self.t("nothing_to_restore")
        text = body.decode("utf-8", "replace") if body else None
        try:
            self.store.restore(query["deleted"][0], text)
        except Gone:
            self.log("restore: too late")
            return HTTPStatus.GONE, self.t("gone")
        except StorageFull:
            self.log("restore: storage full")
            return HTTPStatus.INSUFFICIENT_STORAGE, self.t("storage_full_retry")
        self.log("restore" + (" edited" if text is not None else ""))
        return "ok"

    def purge(self, query, body):
        """Delete one entry of the bin for good."""
        try:
            self.store.purge(query.get("deleted", [""])[0])
        except Gone:
            return HTTPStatus.GONE, self.t("gone")
        self.log("delete for good")
        return "ok"
