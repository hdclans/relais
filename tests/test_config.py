"""Reading RELAIS_* variables."""

import unittest
from pathlib import Path

import helpers  # noqa: F401  (puts the project on sys.path)

from relais.config import MB, ROOT, Config, ConfigError


class ConfigTest(unittest.TestCase):
    def test_defaults(self):
        config = Config.from_env({})
        self.assertEqual((config.host, config.port, config.lang), ("0.0.0.0", 789, "fr"))
        self.assertEqual(config.data, ROOT / "data")
        self.assertEqual((config.max_upload, config.max_storage, config.ttl), (200 * MB, 2048 * MB, 168 * 3600))

    def test_values(self):
        config = Config.from_env({
            "RELAIS_HOST": "127.0.0.1", "RELAIS_PORT": "8080", "RELAIS_DIR": "/srv/relais",
            "RELAIS_MAX_UPLOAD": "10", "RELAIS_MAX_STORAGE": "100", "RELAIS_TTL": "0.5",
            "RELAIS_LANG": " EN ",
        })
        self.assertEqual((config.host, config.port, config.data), ("127.0.0.1", 8080, Path("/srv/relais")))
        self.assertEqual((config.max_upload, config.max_storage, config.ttl), (10 * MB, 100 * MB, 1800))
        self.assertEqual(config.lang, "en")

    def test_errors_name_the_variable(self):
        for env, message in (
            ({"RELAIS_PORT": "abc"}, "RELAIS_PORT must be a number"),
            ({"RELAIS_PORT": "70000"}, "RELAIS_PORT must be between"),
            ({"RELAIS_MAX_UPLOAD": "-1"}, "RELAIS_MAX_UPLOAD must not be negative"),
            ({"RELAIS_TTL": "soon"}, "RELAIS_TTL must be a number"),
            ({"RELAIS_LANG": "de"}, "RELAIS_LANG must be one of: fr, en"),
        ):
            with self.assertRaisesRegex(ConfigError, message):
                Config.from_env(env)


if __name__ == "__main__":
    unittest.main()
