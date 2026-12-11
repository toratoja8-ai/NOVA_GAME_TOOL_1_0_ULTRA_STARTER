import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import main as app
from src.game_services import parse_epic_manifest, parse_gog_info, parse_steam_manifest, normalize_game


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

    def test_library_round_trip_and_legacy_migration(self):
        sample = [{"name": "Example", "path": r"D:\\Games\\example.exe", "store": "Lokalna", "total_minutes": 12}]
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / "library.json"
            with patch.object(app, "DB_FILE", db_file):
                app.save_games(sample, db_file)
                loaded = app.load_games(db_file)
                self.assertEqual(loaded[0]["name"], "Example")
                self.assertEqual(loaded[0]["total_seconds"], 720)
                self.assertFalse(loaded[0]["favorite"])
                self.assertFalse(db_file.with_suffix(".tmp").exists())

    def test_invalid_library_file_does_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            db_file = Path(directory) / "library.json"
            db_file.write_text("{broken json", encoding="utf-8")
            self.assertEqual(app.load_games(db_file), [])

    def test_profile_files_are_separate(self):
        self.assertNotEqual(app.profile_library_file("default"), app.profile_library_file("player-two"))

    def test_active_profile_is_persisted_and_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / "settings.json"
            with patch.object(app, "SETTINGS_FILE", settings):
                app.save_active_profile("player-two")
                self.assertEqual(app.load_active_profile([{"id": "default"}, {"id": "player-two"}]), "player-two")
                self.assertEqual(app.load_active_profile([{"id": "default"}]), "default")

    def test_time_format(self):
        self.assertEqual(app.format_playtime(3665), "1 godz. 1 min")


class LauncherManifestTests(unittest.TestCase):
    def test_parse_steam_acf_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            steamapps = Path(directory) / "steamapps"
            game_dir = steamapps / "common" / "SampleGame"
            game_dir.mkdir(parents=True)
            manifest = steamapps / "appmanifest_12345.acf"
            manifest.write_text(
                '"AppState" { "appid" "12345" "name" "Sample Game" "installdir" "SampleGame" }',
                encoding="utf-8",
            )
            game = parse_steam_manifest(manifest)
            self.assertEqual(game["name"], "Sample Game")
            self.assertEqual(game["appid"], "12345")
            self.assertEqual(game["store"], "Steam")
            self.assertTrue(game_dir.is_dir())

    def test_parse_epic_item_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            game_dir = root / "EpicTitle"
            game_dir.mkdir()
            exe = game_dir / "Binaries" / "Game.exe"
            exe.parent.mkdir()
            exe.write_bytes(b"")
            item = root / "sample.item"
            item.write_text(json.dumps({
                "DisplayName": "Epic Sample",
                "AppName": "epic-sample",
                "InstallLocation": str(game_dir),
                "LaunchExecutable": "Binaries/Game.exe",
            }), encoding="utf-8")
            game = parse_epic_manifest(item)
            self.assertEqual(game["name"], "Epic Sample")
            self.assertEqual(Path(game["path"]), exe)

    def test_parse_gog_info_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exe = root / "game.exe"
            exe.write_bytes(b"")
            info = root / "goggame-987.info"
            info.write_text(json.dumps({
                "name": "GOG Sample",
                "gameId": 987,
                "playTasks": [{"isPrimary": True, "path": "game.exe"}],
            }), encoding="utf-8")
            game = parse_gog_info(info)
            self.assertEqual(game["name"], "GOG Sample")
            self.assertEqual(game["appid"], "987")
            self.assertEqual(Path(game["path"]), exe)

    def test_normalize_legacy_game_preserves_data(self):
        game = normalize_game({"name": "Old Game", "total_minutes": 31, "launch_count": 4})
        self.assertEqual(game["total_seconds"], 1860)
        self.assertEqual(game["launch_count"], 4)
        self.assertIn("favorite", game)


if __name__ == "__main__":
    unittest.main()
