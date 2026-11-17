"""The store on its own, without HTTP."""

import shutil
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts the project on sys.path)

from relais.storage import Store, safe_name, unique_path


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
