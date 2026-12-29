"""Shared commands and files on local disk, with quotas, a 10-minute bin and expiry.

Layout of the data directory:
    clips.json    shared commands
    files/        shared files
    incoming/     uploads in progress, moved into files/ once complete
    deleted.json  commands in the bin
    deleted/      files in the bin, named "<deleted at, ns>-<name>"
    secret        signing key of the browser check (teampaste.check), also the salt of the password
                  fingerprint (teampaste.auth): without it, everyone signs in again
    sessions.json who is signed in, when TEAMPASTE_AUTH asks for it (teampaste.auth)

Whatever is deleted, one by one or by "clear all", stays in the bin for UNDO_WINDOW:
it can be restored (a command possibly edited first) or deleted for good.

Every public method takes the store lock itself and calls notify() when the
shared content changed, so open pages update.
"""

import contextlib
import json
import os
import re
import threading
import time
from pathlib import Path

MAX_CLIP = 256 * 1024     # bytes per command
MAX_CLIPS = 200           # commands kept on disk, in the list and in the bin
API_CLIPS = 30            # commands sent to the UI
API_BIN = 50              # bin entries sent to the UI
UNDO_WINDOW = 600         # seconds a deleted command or file stays in the bin
WINDOWS = os.name == "nt"
MAX_NAME = 200            # bytes of a file name: room left for " (n)" and the bin prefix within 255


class Gone(Exception):
    """Not in the bin: unknown id, or the 10 minutes have passed."""


class StorageFull(Exception):
    def __init__(self, used):
        super().__init__(used)
        self.used = used


def write_private(path, text):
    """Replace a file at once, readable by the service only. Flushed to disk before it replaces the
    old one, so a crash or a power cut keeps one of the two."""
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)  # a leftover would keep its own permissions
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(path)


def safe_name(name):
    """Reduce a client-supplied file name to a plain name inside files/: no folder, no control
    character (a NUL makes the file system calls fail), at most MAX_NAME bytes."""
    name = "".join(c for c in name if c >= " " and c != "\x7f")
    name = name.replace("\\", "/").rstrip("/").rpartition("/")[2].strip()
    if WINDOWS:
        name = windows_name(name)
    return shorten(name) if name not in ("", ".", "..") else "file"


def windows_name(name):
    """A name Windows takes as it is: no reserved character (":" would open a hidden stream of another
    file), no device ("con.txt" is the console), no final dot or space, which it drops in silence."""
    name = re.sub(r'[<>:"|?*]', "_", name).rstrip(". ")
    return re.sub(r"(?i)^(con|prn|aux|nul|conin\$|conout\$|(com|lpt)[0-9¹²³])(?=\s*(\.|$))", r"\1_", name)


def shorten(name):
    """Cut a long name to MAX_NAME bytes of UTF-8, keeping a short extension."""
    if len(name.encode()) <= MAX_NAME:
        return name
    stem, dot, ext = name.rpartition(".")
    suffix = (dot + ext) if stem and len((dot + ext).encode()) <= 16 else ""
    room = MAX_NAME - len(suffix.encode())
    return name[:len(name) - len(suffix)].encode()[:room].decode("utf-8", "ignore").rstrip() + suffix


def valid_clip(clip):
    return isinstance(clip, dict) and isinstance(clip.get("t"), str)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def unique_path(folder, name):
    """`name` inside `folder`, suffixed " (2)", " (3)"... when it is already taken."""
    target = folder / name
    stem, suffix = target.stem, target.suffix
    n = 2
    while target.exists():
        target = folder / f"{stem} ({n}){suffix}"
        n += 1
    return target


def bin_file_name(at_ns, name):
    """Name of a file in deleted/, which is also its undo id: "<deleted at, ns>-<name>"."""
    return f"{at_ns}-{name}"


def split_bin_file_name(token):
    """(deleted at in seconds, original name) of a name made by bin_file_name; (0, token) otherwise."""
    at, _, name = token.partition("-")
    return (int(at) / 1e9, name) if at.isdigit() and name else (0, token)


def deleted_at(entry):
    """Time a file of deleted/ was deleted."""
    return split_bin_file_name(entry.name)[0]


def expired(at, now=None):
    """True once a bin entry deleted at `at` is past UNDO_WINDOW."""
    return (now or time.time()) - at > UNDO_WINDOW


class Store:
    def __init__(self, data, max_upload, max_storage, ttl):
        self.data = Path(data)
        self.max_upload = max_upload
        self.max_storage = max_storage
        self.ttl = ttl
        self.files = self.data / "files"
        self.incoming = self.data / "incoming"
        self.deleted = self.data / "deleted"
        self.clips_file = self.data / "clips.json"
        self.bin_file = self.data / "deleted.json"

        self.lock = threading.Lock()          # guards clips, files, the bin and reserved
        self.changed = threading.Condition()  # wakes live UI streams
        self.version = 0
        self.reserved = 0                     # bytes of uploads in progress, counted against max_storage
        self.state_cache = (None, "")         # ((version, reserved), state_json) of the last state built

        for folder in (self.files, self.incoming, self.deleted):
            folder.mkdir(parents=True, exist_ok=True)
        for leftover in self.incoming.iterdir():
            leftover.unlink(missing_ok=True)
        self.clips = self.load_clips()
        self.bin = self.load_bin()            # undo id "clip-<id>" -> (command, deleted at)

    # -- live updates ----------------------------------------------------------

    def notify(self):
        """Tell every open UI that the shared content changed."""
        with self.changed:
            self.version += 1
            self.changed.notify_all()

    def wait_for_change(self, seen, timeout):
        """The current version, as soon as it differs from `seen` or after `timeout` seconds."""
        with self.changed:
            self.changed.wait_for(lambda: self.version != seen, timeout=timeout)
            return self.version

    # -- reading ---------------------------------------------------------------

    @staticmethod
    def read_json(path):
        """A saved list, or [] when the file is missing, corrupted or not a list."""
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return []
        return value if isinstance(value, list) else []

    def load_clips(self):
        """Read saved commands; entries of the wrong shape are dropped, so the server always starts."""
        now = time.time()
        clips = [clip for clip in self.read_json(self.clips_file) if valid_clip(clip)]
        for i, clip in enumerate(clips):
            clip["id"] = str(clip.get("id", i))
            if not number(clip.get("at")):
                clip["at"] = now
        return clips[-MAX_CLIPS:]

    def load_bin(self):
        kept = {}
        for entry in self.read_json(self.bin_file):
            if (isinstance(entry, list) and len(entry) == 3 and isinstance(entry[0], str)
                    and entry[0].startswith("clip-") and valid_clip(entry[1]) and number(entry[2])):
                kept[entry[0]] = (entry[1], entry[2])
        return kept

    def stored_files(self):
        return [f for f in self.files.iterdir() if f.is_file()]

    def list_files(self):
        """Shared files, newest first."""
        entries = []
        for f in self.stored_files():
            try:
                st = f.stat()
            except FileNotFoundError:  # removed while listing
                continue
            entries.append((st.st_mtime, {
                "n": f.name,
                "s": st.st_size,
                "at": st.st_mtime,
            }))
        return [e for _, e in sorted(entries, key=lambda x: x[0], reverse=True)]

    def list_bin(self):
        """The bin, most recently deleted first: commands {"k": "clip", "t"} and files {"k": "file", "n", "s"},
        each with "at", the deletion time in seconds (the page shows it in the viewer's time zone)."""
        entries = [(at, {"id": token, "k": "clip", "t": clip["t"], "at": at})
                   for token, (clip, at) in list(self.bin.items()) if not expired(at)]
        for f in list(self.deleted.iterdir()):
            try:
                size = f.stat().st_size
            except FileNotFoundError:  # restored or purged while listing
                continue
            at, name = split_bin_file_name(f.name)
            if not expired(at):
                entries.append((at, {"id": f.name, "k": "file", "n": name, "s": size, "at": at}))
        entries.sort(key=lambda e: e[0], reverse=True)
        return [e for _, e in entries[:API_BIN]]

    def state_json(self):
        """What the UI shows: latest commands, files, the bin and space left. Built under the lock
        once per change and shared by every open page, however many there are."""
        with self.lock:
            key = (self.version, self.reserved)
            if self.state_cache[0] == key:
                return self.state_cache[1]
            files = self.list_files()
            free = self.max_storage - self.reserved - sum(f["s"] for f in files)
            state = json.dumps({
                "clips": self.clips[-API_CLIPS:][::-1],
                "files": files,
                "bin": self.list_bin(),
                "limits": {"upload": self.max_upload, "free": max(0, free)},
            }, ensure_ascii=False)
            self.state_cache = (key, state)
            return state

    def latest(self):
        return self.clips[-1]["t"] if self.clips else ""

    def file_path(self, name):
        return self.files / safe_name(name)

    # -- writing, lock held ----------------------------------------------------

    def save_clips(self):
        write_private(self.clips_file, json.dumps(self.clips, ensure_ascii=False))

    def save_bin(self):
        entries = [[token, clip, at] for token, (clip, at) in self.bin.items()]
        write_private(self.bin_file, json.dumps(entries, ensure_ascii=False))

    def new_clip(self, text):
        return {"id": str(time.time_ns()), "t": text, "at": time.time()}

    def bin_clip(self, clip, at):
        """Put a command in the bin; the oldest ones go beyond MAX_CLIPS."""
        self.bin["clip-" + clip["id"]] = (clip, at)
        for token in sorted(self.bin, key=lambda k: self.bin[k][1])[:-MAX_CLIPS]:
            del self.bin[token]

    def bin_file_entry(self, path, at_ns):
        """Move a shared file into the bin; returns its undo id."""
        token = bin_file_name(at_ns, path.name)
        path.replace(self.deleted / token)
        return token

    def cap_bin(self):
        """Keep the files of the bin within the storage quota: the oldest deletions go first."""
        entries = sorted(self.deleted.iterdir(), key=lambda f: f.name)
        total = sum(f.stat().st_size for f in entries)
        for f in entries[:-1]:
            if total <= self.max_storage:
                break
            total -= f.stat().st_size
            f.unlink(missing_ok=True)

    def storage_used(self):
        """Bytes taken by shared files plus uploads in progress."""
        total = self.reserved
        for f in self.stored_files():
            with contextlib.suppress(FileNotFoundError):  # removed while counting
                total += f.stat().st_size
        return total

    def restore_file(self, token):
        source = self.deleted / token
        used = self.storage_used()
        if used + source.stat().st_size > self.max_storage:
            raise StorageFull(used)
        source.replace(unique_path(self.files, split_bin_file_name(token)[1]))

    def restore_clip(self, clip, text=None):
        """Back in place; an edited command comes back as a new one, on top."""
        if text is not None and text != clip["t"]:
            clip = self.new_clip(text)
        self.clips.append(clip)
        self.clips.sort(key=lambda c: c["at"])
        del self.clips[:-MAX_CLIPS]

    def file_token(self, token):
        """True for an id that names a file of the bin, still within UNDO_WINDOW, and nothing else."""
        at, _ = split_bin_file_name(token)
        return (safe_name(token) == token and at > 0 and not expired(at)
                and (self.deleted / token).is_file())

    def clip_token(self, token):
        """True for an id that names a command of the bin, still within UNDO_WINDOW."""
        return token.startswith("clip-") and token in self.bin and not expired(self.bin[token][1])

    # -- commands --------------------------------------------------------------

    def add_clip(self, text):
        with self.lock:
            self.clips.append(self.new_clip(text))
            del self.clips[:-MAX_CLIPS]
            self.save_clips()
        self.notify()

    def delete_clip(self, clip_id):
        """Returns the undo id, or "" when there is no such command."""
        with self.lock:
            for i, clip in enumerate(self.clips):
                if clip["id"] == clip_id:
                    del self.clips[i]
                    self.bin_clip(clip, time.time())
                    self.save_clips()
                    self.save_bin()
                    break
            else:
                return ""
        self.notify()
        return "clip-" + clip_id

    # -- files -----------------------------------------------------------------

    def reserve(self, length):
        """Count an upload against the quota before it starts; raises StorageFull.
        Check and reservation happen under one lock, so parallel uploads cannot
        overrun the quota together."""
        with self.lock:
            used = self.storage_used()
            if used + length > self.max_storage:
                raise StorageFull(used)
            self.reserved += length

    def release(self, length):
        with self.lock:
            self.reserved -= length

    def incoming_path(self):
        return self.incoming / f"{threading.get_ident()}-{time.time_ns()}"

    def publish(self, tmp, name, reserved):
        """Move a complete upload into files/ under a free name and end its reservation, so open
        pages see the right free space at once; returns its path."""
        with self.lock:
            target = unique_path(self.files, safe_name(name))
            tmp.replace(target)
            self.reserved -= reserved
        self.notify()
        return target

    def delete_file(self, name):
        """Move a shared file into the bin; returns its undo id, or "" if it is gone."""
        with self.lock:
            try:
                token = self.bin_file_entry(self.files / safe_name(name), time.time_ns())
            except FileNotFoundError:
                return ""
            self.cap_bin()
        self.notify()
        return token

    # -- the bin ---------------------------------------------------------------

    def clear(self):
        """Move every command and file into the bin."""
        with self.lock:
            now = time.time()
            for clip in self.clips:
                self.bin_clip(clip, now)
            self.clips.clear()
            at_ns = time.time_ns()
            for f in self.stored_files():
                self.bin_file_entry(f, at_ns)
            self.cap_bin()
            self.save_clips()
            self.save_bin()
        self.notify()

    def restore(self, token, text=None):
        """Put one command (with `text` if it was edited) or file back; raises Gone or StorageFull."""
        with self.lock:
            if self.clip_token(token):
                self.restore_clip(self.bin.pop(token)[0], text)
                self.save_clips()
                self.save_bin()
            elif self.file_token(token):
                self.restore_file(token)
            else:
                raise Gone
        self.notify()

    def restore_all(self):
        """Put the whole bin back; returns how many entries came back. Commands come back while
        the list has room (MAX_CLIPS), newest first: the others stay in the bin rather than being
        lost. Raises StorageFull when some files do not fit: the others are back, those stay in the bin."""
        with self.lock:
            room = MAX_CLIPS - len(self.clips)
            tokens = sorted((t for t in self.bin if self.clip_token(t)),
                            key=lambda t: self.bin[t][0]["at"], reverse=True)
            for token in tokens[:max(0, room)]:
                self.restore_clip(self.bin.pop(token)[0])
            count = min(len(tokens), max(0, room))
            full = None
            for f in sorted(self.deleted.iterdir(), key=lambda f: f.name):
                if not self.file_token(f.name):
                    continue
                try:
                    self.restore_file(f.name)
                    count += 1
                except StorageFull as err:
                    full = err
            self.save_clips()
            self.save_bin()
        if count:
            self.notify()
        if full:
            raise full
        return count

    def purge(self, token):
        """Delete one entry of the bin for good; raises Gone."""
        with self.lock:
            if self.clip_token(token):
                del self.bin[token]
                self.save_bin()
            elif self.file_token(token):
                (self.deleted / token).unlink()
            else:
                raise Gone
        self.notify()

    # -- expiry ----------------------------------------------------------------

    def expire(self):
        """Drop commands and files older than ttl, and bin entries older than UNDO_WINDOW."""
        removed = False
        now = time.time()
        with self.lock:
            if self.ttl > 0:
                limit = now - self.ttl
                kept = [c for c in self.clips if c["at"] >= limit]
                if len(kept) != len(self.clips):
                    self.clips[:] = kept
                    self.save_clips()
                    removed = True
                for f in self.stored_files():
                    if f.stat().st_mtime < limit:
                        f.unlink(missing_ok=True)
                        removed = True
            for entry in self.deleted.iterdir():
                if expired(deleted_at(entry), now):
                    entry.unlink(missing_ok=True)
                    removed = True
            stale = [token for token, (_, at) in self.bin.items() if expired(at, now)]
            for token in stale:
                del self.bin[token]
            if stale:
                self.save_bin()
                removed = True
        if removed:
            self.notify()
