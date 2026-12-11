"""Local game-library discovery helpers for NOVA GAME TOOL.

Only reads official/local launcher manifests and installation metadata. It never
modifies launcher files or game installations.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any


def _steam_roots() -> list[Path]:
    candidates = [
        Path(os.getenv("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam",
        Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Steam",
        Path("C:/Steam"),
        Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "Steam",
    ]
    try:
        import winreg
        registry_locations = [
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        ]
        for hive, key_path, value_name in registry_locations:
            try:
                with winreg.OpenKey(hive, key_path) as key:
                    install_path, _ = winreg.QueryValueEx(key, value_name)
                    if install_path:
                        candidates.append(Path(install_path))
            except OSError:
                continue
    except ImportError:
        pass

    roots: set[Path] = set()
    for install in candidates:
        steamapps = install / "steamapps"
        if not steamapps.is_dir():
            continue
        roots.add(steamapps / "common")
        vdf = steamapps / "libraryfolders.vdf"
        if vdf.is_file():
            try:
                text = vdf.read_text(encoding="utf-8", errors="ignore")
                for raw in re.findall(r'"path"\s+"((?:[^"\\]|\\.)*)"', text):
                    library = Path(raw.replace("\\\\", "\\"))
                    roots.add(library / "steamapps" / "common")
            except OSError:
                continue
    return sorted(roots, key=lambda p: str(p).casefold())


def parse_steam_manifest(path: Path) -> dict[str, Any] | None:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    def field(name: str) -> str | None:
        match = re.search(r'"' + re.escape(name) + r'"\s+"([^"]*)"', text)
        return match.group(1) if match else None
    appid, name, install_dir = field("appid"), field("name"), field("installdir")
    if not appid or not name or not install_dir:
        return None
    root = path.parent / "common" / install_dir
    if not root.is_dir():
        return None
    return {
        "name": name,
        "path": "",
        "install_dir": str(root),
        "store": "Steam",
        "appid": appid,
        "launcher_uri": f"steam://rungameid/{appid}",
        "added": None,
        "launch_count": 0,
        "last_played": None,
        "total_minutes": 0,
        "total_seconds": 0,
        "favorite": False,
        "detected": True,
    }


def _epic_manifest_dirs() -> list[Path]:
    program_data = Path(os.getenv("PROGRAMDATA", "C:/ProgramData"))
    return [
        program_data / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests",
        Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) /
        "EpicGamesLauncher" / "Saved" / "Data" / "Manifests",
    ]


def parse_epic_manifest(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    name = data.get("DisplayName") or data.get("AppName")
    app_name = data.get("AppName")
    install = data.get("InstallLocation")
    if not name or not app_name or not install:
        return None
    install_dir = Path(install)
    executable = data.get("LaunchExecutable") or ""
    game_path = install_dir / executable if executable else Path()
    if executable and not game_path.is_file():
        game_path = Path()
    return {
        "name": str(name),
        "path": str(game_path) if str(game_path) != "." else "",
        "install_dir": str(install_dir),
        "store": "Epic Games",
        "appid": str(app_name),
        "launcher_uri": f"com.epicgames.launcher://apps/{app_name}?action=launch&silent=true",
        "added": None,
        "launch_count": 0,
        "last_played": None,
        "total_minutes": 0,
        "total_seconds": 0,
        "favorite": False,
        "detected": True,
    }


def _gog_roots() -> list[Path]:
    roots = [
        Path(os.getenv("ProgramFiles(x86)", "C:/Program Files (x86)")) / "GOG Galaxy" / "Games",
        Path(os.getenv("ProgramFiles", "C:/Program Files")) / "GOG Galaxy" / "Games",
        Path("C:/GOG Games"),
        Path("D:/GOG Games"),
    ]
    configured = os.getenv("GOG_GAMES_PATH", "")
    roots.extend(Path(item.strip()) for item in configured.split(os.pathsep) if item.strip())
    return roots


def parse_gog_info(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    name = data.get("name") or data.get("gameName")
    game_id = data.get("gameId") or data.get("rootGameId")
    if not name or not game_id:
        return None
    install_dir = path.parent
    executable = ""
    tasks = data.get("playTasks") or []
    primary = next((task for task in tasks if task.get("isPrimary")), None)
    task = primary or (tasks[0] if tasks else None)
    if task and task.get("path"):
        candidate = Path(task["path"])
        if not candidate.is_absolute():
            candidate = install_dir / candidate
        if candidate.is_file():
            executable = str(candidate)
    return {
        "name": str(name),
        "path": executable,
        "install_dir": str(install_dir),
        "store": "GOG",
        "appid": str(game_id),
        "launcher_uri": f"goggalaxy://openGameView/{game_id}",
        "added": None,
        "launch_count": 0,
        "last_played": None,
        "total_minutes": 0,
        "total_seconds": 0,
        "favorite": False,
        "detected": True,
    }


def discover_installed_games() -> list[dict[str, Any]]:
    """Read installed game manifests from Steam, Epic Games and GOG."""
    found: dict[str, dict[str, Any]] = {}
    for root in _steam_roots():
        if not root.is_dir():
            continue
        for manifest in root.parent.glob("appmanifest_*.acf"):
            game = parse_steam_manifest(manifest)
            if game:
                found[f"steam:{game['appid']}"] = game

    for directory in _epic_manifest_dirs():
        if not directory.is_dir():
            continue
        try:
            manifests = list(directory.glob("*.item"))
        except OSError:
            continue
        for manifest in manifests:
            game = parse_epic_manifest(manifest)
            if game:
                found[f"epic:{game['appid']}"] = game

    for root in _gog_roots():
        if not root.is_dir():
            continue
        try:
            infos = list(root.rglob("goggame-*.info"))
        except OSError:
            continue
        for info in infos:
            game = parse_gog_info(info)
            if game:
                found[f"gog:{game['appid']}"] = game

    return sorted(found.values(), key=lambda item: item["name"].casefold())


def normalize_game(game: dict[str, Any]) -> dict[str, Any]:
    """Add new-version fields without dropping data from an older library."""
    result = dict(game)
    result.setdefault("favorite", False)
    result.setdefault("total_seconds", int(result.get("total_minutes", 0)) * 60)
    result.setdefault("total_minutes", int(result.get("total_seconds", 0)) // 60)
    result.setdefault("install_dir", str(Path(result.get("path", "")).parent) if result.get("path") else "")
    result.setdefault("appid", "")
    result.setdefault("launcher_uri", "")
    result.setdefault("cover_path", "")
    result.setdefault("detected", False)
    result.setdefault("launch_count", 0)
    result.setdefault("last_played", None)
    return result
