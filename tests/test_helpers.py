import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import main as app


class LibraryHelpersTests(unittest.TestCase):
    def test_detects_steam_from_library_path(self):
        self.assertEqual(
            app.guess_store(r"D:\\SteamLibrary\\steamapps\\common\\Example\\game.exe"),
            "Steam",
        )

    def test_detects_epic_games(self):
        self.assertEqual(
            app.guess_store(r"C:\\Program Files\\Epic Games\\Example\\game.exe"),
            "Epic Games",
        )

    def test_detects_gog(self):
        self.assertEqual(
            app.guess_store(r"C:\\GOG Galaxy\\Games\\Example\\game.exe"),
            "GOG",
        )

    def test_unknown_path_is_local(self):
        self.assertEqual(app.guess_store(r"D:\\MyGames\\Example\\game.exe"), "Lokalna")

    def test_library_round_trip(self):
        sample = [{"name": "Example", "path": r"D:\\Games\\example.exe", "store": "Lokalna"}]
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / "library.json"
            with patch.object(app, "DB_FILE", db_file):
                app.save_games(sample)
                self.assertEqual(app.load_games(), sample)
                self.assertFalse(db_file.with_suffix(".tmp").exists())

    def test_invalid_library_file_does_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / "library.json"
            db_file.write_text("{broken json", encoding="utf-8")
            with patch.object(app, "DB_FILE", db_file):
                self.assertEqual(app.load_games(), [])


if __name__ == "__main__":
    unittest.main()
