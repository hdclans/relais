"""The 10-minute bin: whatever is deleted can be restored (a command edited first) or deleted for good."""

import time
import unittest
import urllib.parse

from helpers import ServerTestCase

from teampaste.config import MB
from teampaste.storage import MAX_CLIPS, UNDO_WINDOW, Store


class BinTest(ServerTestCase):
    def undo(self, token, text=None):
        return self.request("POST", "/undo?deleted=" + urllib.parse.quote(token), text)

    def purge(self, token):
        return self.request("POST", "/purge?deleted=" + urllib.parse.quote(token))

    def bin(self):
        return self.state()["bin"]

    def test_deleted_file_waits_in_the_bin(self):
        self.upload("notes.txt", b"first")
        status, token, _ = self.request("POST", "/del?file=notes.txt")
        self.assertEqual(status, 200)
        self.assertEqual(self.state()["files"], [])
        [entry] = self.bin()
        self.assertEqual((entry["id"], entry["k"], entry["n"], entry["s"]), (token.decode(), "file", "notes.txt", 5))
        self.upload("notes.txt", b"second")
        self.assertEqual(self.undo(token.decode())[0], 200)
        self.assertEqual({f["n"] for f in self.state()["files"]}, {"notes.txt", "notes (2).txt"})
        self.assertEqual((self.store.files / "notes (2).txt").read_bytes(), b"first")
        self.assertEqual(self.bin(), [])
        # An id works once.
        self.assertEqual(self.undo(token.decode())[0], 410)
        # Nothing to delete: no id.
        self.assertEqual(self.request("POST", "/del?file=missing.txt")[:2], (200, b""))

    def test_deleted_command_comes_back_in_place(self):
        for text in (b"one", b"two", b"three"):
            self.request("POST", "/clip", text)
        two = next(c for c in self.state()["clips"] if c["t"] == "two")
        token = self.request("POST", "/del?clip=" + two["id"])[1].decode()
        self.assertEqual([c["t"] for c in self.state()["clips"]], ["three", "one"])
        self.assertEqual([(e["k"], e["t"]) for e in self.bin()], [("clip", "two")])
        self.undo(token)
        self.assertEqual([c["t"] for c in self.state()["clips"]], ["three", "two", "one"])
        self.assertEqual(self.request("POST", "/del?clip=nope")[:2], (200, b""))

    def test_edited_command_comes_back_on_top(self):
        for text in (b"ping 10.0.0.1", b"hostname"):
            self.request("POST", "/clip", text)
        old = next(c for c in self.state()["clips"] if c["t"] == "ping 10.0.0.1")
        token = self.request("POST", "/del?clip=" + old["id"])[1].decode()
        self.assertEqual(self.undo(token, b"ping -t 10.0.0.2")[0], 200)
        self.assertEqual([c["t"] for c in self.state()["clips"]], ["ping -t 10.0.0.2", "hostname"])
        self.assertEqual(self.request("GET", "/raw")[1], b"ping -t 10.0.0.2")

    def test_delete_for_good(self):
        self.upload("a.txt", b"a")
        self.request("POST", "/clip", b"secret command")
        file_token = self.request("POST", "/del?file=a.txt")[1].decode()
        clip_token = self.request("POST", "/del?clip=" + self.state()["clips"][0]["id"])[1].decode()
        for token in (file_token, clip_token):
            self.assertEqual(self.purge(token)[0], 200)
            self.assertEqual(self.undo(token)[0], 410)
            self.assertEqual(self.purge(token)[0], 410)
        self.assertEqual(self.bin(), [])
        self.assertEqual(list(self.store.deleted.iterdir()), [])
        self.assertNotIn("secret command", self.store.bin_file.read_text())

    def test_bin_expires(self):
        self.upload("old.txt", b"o")
        self.request("POST", "/clip", b"old")
        file_token = self.request("POST", "/del?file=old.txt")[1].decode()
        clip_token = self.request("POST", "/del?clip=" + self.state()["clips"][0]["id"])[1].decode()
        stale = f"{time.time_ns() - (UNDO_WINDOW + 5) * 10 ** 9}-old.txt"
        (self.store.deleted / file_token).replace(self.store.deleted / stale)
        command, _ = self.store.bin[clip_token]
        self.store.bin[clip_token] = (command, time.time() - UNDO_WINDOW - 5)
        self.store.expire()
        self.assertEqual((list(self.store.deleted.iterdir()), self.bin()), ([], []))
        for token in (stale, clip_token):
            self.assertEqual(self.undo(token)[0], 410)

    def test_nothing_comes_back_after_the_window(self):
        """Between the end of the window and the next expiry run, entries can no longer be restored."""
        self.upload("late.txt", b"l")
        self.request("POST", "/clip", b"late")
        file_token = self.request("POST", "/del?file=late.txt")[1].decode()
        clip_token = self.request("POST", "/del?clip=" + self.state()["clips"][0]["id"])[1].decode()
        stale = f"{time.time_ns() - (UNDO_WINDOW + 5) * 10 ** 9}-late.txt"
        (self.store.deleted / file_token).replace(self.store.deleted / stale)
        command, _ = self.store.bin[clip_token]
        self.store.bin[clip_token] = (command, time.time() - UNDO_WINDOW - 5)
        self.store.notify()
        self.assertEqual(self.bin(), [])
        for token in (stale, clip_token):
            self.assertEqual(self.undo(token)[0], 410)
            self.assertEqual(self.purge(token)[0], 410)
        self.assertEqual(self.request("POST", "/undo")[1].decode(), "rien à restaurer")
        self.assertEqual(self.state()["clips"], [])

    def test_bin_times_are_sent_as_seconds(self):
        self.upload("t.txt", b"t")
        self.request("POST", "/clip", b"t")
        self.request("POST", "/clear")
        for entry in self.bin():
            self.assertNotIn("ts", entry)
            self.assertLess(abs(entry["at"] - time.time()), 60)

    def test_restore_all_never_loses_commands(self):
        """With the list nearly full, "restore all" brings back what fits and keeps the rest in the bin."""
        with self.store.lock:
            for i in range(MAX_CLIPS):
                self.store.clips.append(self.store.new_clip(f"c{i}"))
        for clip in list(self.store.clips[-5:]):
            self.request("POST", "/del?clip=" + clip["id"])
        for i in range(3):
            self.request("POST", "/clip", f"new{i}".encode())
        self.assertEqual(self.request("POST", "/undo")[0], 200)
        texts = [c["t"] for c in self.store.clips]
        self.assertEqual(len(texts), MAX_CLIPS)
        self.assertIn("c199", texts)
        self.assertNotIn("c195", texts)
        self.assertEqual(sorted(e["t"] for e in self.bin()), ["c195", "c196", "c197"])

    def test_bad_ids(self):
        (self.data / "outside.txt").write_text("x")
        try:
            for token in ("../outside.txt", "1-../../outside.txt", "clip-nope", "123", "secret"):
                self.assertEqual(self.undo(token)[0], 410, token)
                self.assertEqual(self.purge(token)[0], 410, token)
            self.assertEqual(self.purge("")[0], 410)
            self.assertTrue((self.data / "outside.txt").exists())
            self.assertTrue((self.data / "secret").exists())
        finally:
            (self.data / "outside.txt").unlink()

    def test_restore_respects_the_quota(self):
        self.upload("a.bin", b"x" * MB)
        self.upload("b.bin", b"x" * MB)
        token = self.request("POST", "/del?file=a.bin")[1].decode()
        self.assertEqual(self.upload("c.bin", b"x" * MB)[0], 200)
        self.assertEqual(self.undo(token)[0], 507)
        # The bin itself stays within the quota: the oldest deletions go first.
        for name in ("b.bin", "c.bin"):
            self.request("POST", "/del?file=" + name)
        self.assertLessEqual(sum(f.stat().st_size for f in self.store.deleted.iterdir()), self.store.max_storage)
        self.assertEqual(len(list(self.store.deleted.iterdir())), 2)

    def test_clear_fills_the_bin(self):
        self.request("POST", "/clip", b"keep me")
        self.upload("notes.txt", b"n")
        self.request("POST", "/clear")
        state = self.state()
        self.assertEqual((state["clips"], state["files"]), ([], []))
        self.assertEqual(sorted((e["k"], e.get("t") or e["n"]) for e in state["bin"]),
                         [("clip", "keep me"), ("file", "notes.txt")])
        # One entry back, then the rest at once.
        self.undo(next(e["id"] for e in state["bin"] if e["k"] == "file"))
        self.request("POST", "/clip", b"after")
        self.assertEqual(self.request("POST", "/undo")[:2], (200, b"ok"))
        state = self.state()
        self.assertEqual([c["t"] for c in state["clips"]], ["after", "keep me"])
        self.assertEqual([f["n"] for f in state["files"]], ["notes.txt"])
        self.assertEqual(state["bin"], [])
        self.assertEqual(self.request("POST", "/undo")[1].decode(), "rien à restaurer")

    def test_restore_all_stops_at_the_quota(self):
        self.upload("a.bin", b"x" * MB)
        self.upload("b.bin", b"x" * MB)
        self.request("POST", "/clear")
        self.upload("c.bin", b"x" * MB)
        self.assertEqual(self.request("POST", "/undo")[0], 507)
        self.assertEqual(len(self.state()["files"]), 2)
        self.assertEqual(len(self.bin()), 1)

    def test_bin_survives_a_restart(self):
        self.request("POST", "/clip", b"still there")
        self.request("POST", "/del?clip=" + self.state()["clips"][0]["id"])
        config = self.config
        store = Store(config.data, max_upload=config.max_upload, max_storage=config.max_storage, ttl=config.ttl)
        self.assertEqual([e["t"] for e in store.list_bin()], ["still there"])


if __name__ == "__main__":
    unittest.main()
