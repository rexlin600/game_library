import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote_plus

from app.core.config import Settings


class DatabaseConfigTests(unittest.TestCase):
    def setUp(self):
        self._env_patch = patch(
            "app.core.config.ENV_PATH",
            Path("/tmp/missing.game-library.env"),
        )
        self._env_patch.start()

    def tearDown(self):
        self._env_patch.stop()

    def test_assembles_mysql_async_url(self):
        settings = Settings(
            MYSQL_HOST="db.example",
            MYSQL_PORT=3307,
            MYSQL_USER="alice",
            MYSQL_PASSWORD="p@ss:word",
            MYSQL_DATABASE="vault",
            DATABASE_URL="",
        )
        expected_password = quote_plus("p@ss:word")
        self.assertEqual(
            settings.sqlalchemy_database_url,
            f"mysql+asyncmy://alice:{expected_password}@db.example:3307/vault?charset=utf8mb4",
        )

    def test_database_url_overrides_split_fields(self):
        settings = Settings(
            MYSQL_HOST="ignored",
            DATABASE_URL="mysql+asyncmy://x:y@localhost:3306/z?charset=utf8mb4",
        )
        self.assertEqual(
            settings.sqlalchemy_database_url,
            "mysql+asyncmy://x:y@localhost:3306/z?charset=utf8mb4",
        )

    def test_game_library_port_defaults_and_clamps(self):
        settings = Settings(GAME_LIBRARY_PORT=8080)
        self.assertEqual(settings.effective_game_library_port, 8080)
        settings.GAME_LIBRARY_PORT = 9000
        self.assertEqual(settings.effective_game_library_port, 9000)
        settings.GAME_LIBRARY_PORT = 0
        self.assertEqual(settings.effective_game_library_port, 1)
        settings.GAME_LIBRARY_PORT = 70000
        self.assertEqual(settings.effective_game_library_port, 65535)

    def test_rejects_non_mysql_database_url(self):
        settings = Settings(
            DATABASE_URL="sqlite+aiosqlite:///./storage/game_vault.db",
        )
        with self.assertRaises(ValueError):
            _ = settings.sqlalchemy_database_url
