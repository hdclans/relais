"""The store on its own, without HTTP."""

import shutil
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts the project on sys.path)

from relais.check import load_secret
from relais.storage import MAX_NAME, Store, safe_name, unique_path


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp(prefix="relais-store-"))
        self.addCleanup(shutil.rmtree, self.data, True)

    def store(self):
        return Store(self.data, max_upload=1000, max_storage=1000, ttl=0)

    def test_safe_names(self):
        for name, expected in (("a.txt", "a.txt"), ("..\\..\\x.txt", "x.txt"), ("dir/", "dir"),
                               ("  ", "file"), (".", "file"), ("..", "file")):
            self.assertEqual(safe_name(name), expected, name)

    def test_control_characters_and_long_names(self):
        self.assertEqual(safe_name("a\x00b\n\x7f.txt"), "ab.txt")
        self.assertEqual(safe_name("\x00"), "file")
        long = safe_name("é" * 300 + ".log")
        self.assertTrue(long.endswith("é.log"))
        self.assertLessEqual(len(long.encode()), MAX_NAME)
        self.assertLessEqual(len(safe_name("x" * 400).encode()), MAX_NAME)

    def test_unique_paths(self):
        (self.data / "a.txt").write_text("")
        (self.data / "a (2).txt").write_text("")
        self.assertEqual(unique_path(self.data, "a.txt").name, "a (3).txt")
        self.assertEqual(unique_path(self.data, "b").name, "b")

    def test_commands_survive_a_restart(self):
        store = self.store()
        store.add_clip("hostname")
        self.assertEqual(self.store().latest(), "hostname")

    def test_corrupted_commands_file_is_tolerated(self):
        (self.data / "clips.json").write_text("{not json")
        self.assertEqual(self.store().clips, [])
        (self.data / "clips.json").write_text('[{"t": "old"}]')
        self.assertEqual(self.store().clips[0]["id"], "0")

    def test_saved_data_of_the_wrong_shape_is_skipped(self):
        for clips in ('{"t": "x"}', '[1, "x", {"id": 3}, {"t": 5}, {"t": "kept", "at": "soon"}]'):
            (self.data / "clips.json").write_text(clips)
            (self.data / "deleted.json").write_text('[["clip-1", {"t": "old"}, 5], ["clip-2", "x", 5], [1, 2], 3]')
            store = self.store()
            self.assertEqual([c["t"] for c in store.clips], [] if clips.startswith("{") else ["kept"])
            self.assertEqual(list(store.bin), ["clip-1"])
            store.state_json()

    def test_empty_or_truncated_signing_key_is_replaced(self):
        path = self.data / "secret"
        for content in ("", "abcd", "zz"):
            path.write_text(content)
            secret = load_secret(path)
            self.assertEqual(len(secret), 32)
            self.assertEqual(load_secret(path), secret)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_leftover_uploads_are_removed_at_start(self):
        (self.data / "incoming").mkdir()
        (self.data / "incoming" / "half").write_bytes(b"x")
        self.assertEqual(list(self.store().incoming.iterdir()), [])

    def test_no_expiry_when_ttl_is_zero(self):
        store = self.store()
        store.add_clip("forever")
        store.clips[0]["at"] = 0
        store.expire()
        self.assertEqual(store.latest(), "forever")


if __name__ == "__main__":
    unittest.main()
