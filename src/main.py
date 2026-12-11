import sys, os, json, subprocess, time, platform, uuid, shutil, urllib.request
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QRunnable, QObject, Signal, QThreadPool, QUrl
from PySide6.QtGui import QPixmap, QIcon, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QListWidgetItem, QFileDialog, QTabWidget,
    QFrame, QMessageBox, QLineEdit, QComboBox, QFormLayout, QSplitter,
    QDialog, QDialogButtonBox, QGridLayout, QCheckBox, QInputDialog
)

try:
    from .game_services import discover_installed_games, normalize_game
except ImportError:
    from game_services import discover_installed_games, normalize_game

APP_NAME = "NOVA GAME TOOL"
APP_VERSION = "1.2 ULTRA"
DATA_DIR = Path(os.getenv("APPDATA") or Path.home()) / "NOVA_GAME_TOOL"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = DATA_DIR / "library.json"
PROFILE_FILE = DATA_DIR / "profiles.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
PROFILE_DIR = DATA_DIR / "profiles"
COVER_DIR = DATA_DIR / "covers"
COVER_DIR.mkdir(parents=True, exist_ok=True)
EXCLUDED_EXE_WORDS = ("unins", "setup", "crash", "helper", "redist", "updater", "launcher")

STYLE = """
QMainWindow, QWidget { background:#080d18; color:#eaf1ff; font-family:'Segoe UI'; }
QLabel#brand { color:#55d6ff; font-size:27px; font-weight:900; letter-spacing:2px; }
QLabel#sub { color:#8296b8; font-size:10px; letter-spacing:1px; }
QFrame#panel { background:#101a2b; border:1px solid #233b5c; border-radius:13px; }
QFrame#tile { background:#13243a; border:1px solid #254768; border-radius:10px; }
QPushButton { background:#172b45; color:#edf5ff; border:1px solid #2a4d72; border-radius:8px; padding:9px 13px; }
QPushButton:hover { background:#1d4165; border-color:#55d6ff; }
QPushButton#primary { background:#087eae; border:1px solid #28baf4; font-weight:700; }
QPushButton#danger { background:#49202b; border-color:#87384b; }
QListWidget, QLineEdit, QComboBox { background:#0b1423; border:1px solid #263d5c; border-radius:7px; padding:8px; }
QListWidget::item { padding:10px; border-bottom:1px solid #1c2c44; }
QListWidget::item:selected { background:#123c5a; border-radius:5px; }
QTabWidget::pane { border:1px solid #233b5c; border-radius:10px; }
QTabBar::tab { background:#101a2b; padding:11px 18px; margin-right:4px; border-top-left-radius:7px; border-top-right-radius:7px; }
QTabBar::tab:selected { background:#123653; color:#61d9ff; }
QCheckBox { spacing:7px; color:#cfe3ff; }
"""

def load_games(db_file=DB_FILE):
    if not db_file.exists():
        return []
    try:
        data = json.loads(db_file.read_text(encoding="utf-8"))
        return [normalize_game(item) for item in data if isinstance(item, dict)] if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []

def save_games(games, db_file=DB_FILE):
    db_file.parent.mkdir(parents=True, exist_ok=True)
    temp = db_file.with_suffix(".tmp")
    temp.write_text(json.dumps(games, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(db_file)

def load_profiles():
    default = [{"id": "default", "name": "Główny profil"}]
    try:
        profiles = json.loads(PROFILE_FILE.read_text(encoding="utf-8")) if PROFILE_FILE.exists() else default
        if not isinstance(profiles, list):
            return default
        clean = [p for p in profiles if isinstance(p, dict) and p.get("id") and p.get("name")]
        if not any(p["id"] == "default" for p in clean):
            clean.insert(0, default[0])
        return clean or default
    except (OSError, json.JSONDecodeError):
        return default

def save_profiles(profiles):
    temp = PROFILE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(PROFILE_FILE)

def load_active_profile(profiles):
    try:
        value = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        profile_id = value.get("active_profile") if isinstance(value, dict) else None
    except (OSError, json.JSONDecodeError):
        profile_id = None
    available = {profile.get("id") for profile in profiles}
    return profile_id if profile_id in available else "default"

def save_active_profile(profile_id):
    temp = SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps({"active_profile": profile_id}, indent=2), encoding="utf-8")
    temp.replace(SETTINGS_FILE)

def profile_library_file(profile_id):
    return DB_FILE if profile_id == "default" else PROFILE_DIR / f"{profile_id}.json"

def game_identity(game):
    store = str(game.get("store", "Lokalna")).casefold()
    appid = str(game.get("appid", "")).strip()
    if appid:
        return f"{store}:{appid}"
    path = str(game.get("path", "")).strip()
    if path:
        return f"path:{os.path.normcase(os.path.abspath(path))}"
    return f"name:{store}:{str(game.get('name', '')).casefold()}"

def format_playtime(seconds):
    seconds = max(0, int(seconds or 0))
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    if hours:
        return f"{hours} godz. {minutes} min"
    return f"{minutes} min"

def guess_store(path):
    p = str(path).lower().replace("\\", "/")
    if "steamapps" in p or "/steam/" in p: return "Steam"
    if "epic games" in p or "/epic/" in p: return "Epic Games"
    if "gog galaxy" in p or "/gog/" in p: return "GOG"
    return "Lokalna"

class CoverDownloadSignals(QObject):
    finished = Signal(str, str, str)

class CoverDownloadTask(QRunnable):
    def __init__(self, identity, url, destination):
        super().__init__()
        self.identity = identity
        self.url = url
        self.destination = Path(destination)
        self.signals = CoverDownloadSignals()

    def run(self):
        try:
            request = urllib.request.Request(
                self.url,
                headers={"User-Agent": "NOVA-GAME-TOOL/1.2", "Accept": "image/*"}
            )
            with urllib.request.urlopen(request, timeout=15) as response:
                content_type = response.headers.get("Content-Type", "")
                payload = response.read(8 * 1024 * 1024 + 1)
            if not content_type.startswith("image/") or len(payload) > 8 * 1024 * 1024:
                raise ValueError("Serwer nie zwrócił poprawnego obrazu lub plik jest za duży.")
            self.destination.parent.mkdir(parents=True, exist_ok=True)
            temp = self.destination.with_suffix(".tmp")
            temp.write_bytes(payload)
            temp.replace(self.destination)
            self.signals.finished.emit(self.identity, str(self.destination), "")
        except Exception as exc:
            self.signals.finished.emit(self.identity, "", str(exc))

class AddGameDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dodaj grę do biblioteki")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit()
        self.path = QLineEdit()
        self.store = QComboBox()
        self.store.addItems(["Automatycznie", "Steam", "Epic Games", "GOG", "Lokalna"])
        browse = QPushButton("Wybierz plik EXE…")
        browse.clicked.connect(self.pick)
        pathrow = QHBoxLayout()
        pathrow.addWidget(self.path, 1); pathrow.addWidget(browse)
        form.addRow("Nazwa gry:", self.name)
        form.addRow("Plik wykonywalny:", pathrow)
        form.addRow("Platforma:", self.store)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "Wybierz plik gry", "", "Programy (*.exe)")
        if path:
            self.path.setText(path)
            if not self.name.text().strip(): self.name.setText(Path(path).stem)
            if self.store.currentText() == "Automatycznie":
                self.store.setCurrentText(guess_store(path))

    def result_data(self):
        path = self.path.text().strip()
        store = self.store.currentText()
        if store == "Automatycznie": store = guess_store(path)
        return normalize_game({
            "name": self.name.text().strip() or Path(path).stem,
            "path": path, "store": store, "added": datetime.now().isoformat(timespec="seconds"),
            "launch_count": 0, "last_played": None, "total_minutes": 0,
            "total_seconds": 0, "favorite": False
        })

class NovaGameTool(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1320, 850)
        self.setMinimumSize(1040, 700)
        self.profiles = load_profiles()
        self.active_profile_id = load_active_profile(self.profiles)
        self.db_file = profile_library_file(self.active_profile_id)
        self.games = load_games(self.db_file)
        self.session = None
        self.threadpool = QThreadPool.globalInstance()
        self.session_timer = QTimer(self)
        self.session_timer.timeout.connect(self.update_session)
        self.session_timer.start(2000)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        brandcol = QVBoxLayout()
        brand = QLabel("NOVA GAME TOOL"); brand.setObjectName("brand")
        sub = QLabel("ULTRA GAMING CENTER  •  MULTI-LIBRARY"); sub.setObjectName("sub")
        brandcol.addWidget(brand); brandcol.addWidget(sub)
        header.addLayout(brandcol); header.addStretch()
        header.addWidget(QLabel("PROFIL"))
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(165)
        for profile in self.profiles:
            self.profile_combo.addItem(profile["name"], profile["id"])
        self.profile_combo.setCurrentIndex(max(0, self.profile_combo.findData(self.active_profile_id)))
        self.profile_combo.currentIndexChanged.connect(self.switch_profile)
        header.addWidget(self.profile_combo)
        add_profile = QPushButton("＋ Profil")
        add_profile.clicked.connect(self.add_profile)
        header.addWidget(add_profile)
        self.system_status = QLabel("SYSTEM READY")
        self.system_status.setStyleSheet("color:#65e6b4;font-weight:800;")
        header.addWidget(self.system_status)
        root.addLayout(header)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        self.build_dashboard()
        self.build_library()
        self.build_tools()
        self.build_settings()

        footer = QHBoxLayout()
        self.footer_text = QLabel("NOVA CORE • Gotowy do pracy")
        self.footer_text.setStyleSheet("color:#8498b9;")
        footer.addWidget(self.footer_text); footer.addStretch()
        footer.addWidget(QLabel("v1.2 ULTRA"))
        root.addLayout(footer)

        self.refresh_library()

    def panel(self, title, desc=None):
        frame = QFrame(); frame.setObjectName("panel")
        layout = QVBoxLayout(frame)
        heading = QLabel(title); heading.setStyleSheet("font-size:16px;font-weight:800;color:#62d7ff;")
        layout.addWidget(heading)
        if desc:
            description = QLabel(desc); description.setWordWrap(True); description.setStyleSheet("color:#8ea2c2;")
            layout.addWidget(description)
        return frame, layout

    def tile(self, title, value, detail):
        frame = QFrame(); frame.setObjectName("tile")
        layout = QVBoxLayout(frame)
        heading = QLabel(title); heading.setStyleSheet("color:#8da4c6;font-size:10px;font-weight:700;")
        value_label = QLabel(value); value_label.setStyleSheet("color:#62d7ff;font-size:23px;font-weight:900;")
        detail_label = QLabel(detail); detail_label.setStyleSheet("color:#8296b8;font-size:10px;")
        layout.addWidget(heading); layout.addWidget(value_label); layout.addWidget(detail_label)
        return frame, value_label

    def build_dashboard(self):
        tab = QWidget(); outer = QVBoxLayout(tab); outer.setSpacing(12)
        tiles = QGridLayout()
        self.total_games_tile, self.total_games_value = self.tile("BIBLIOTEKA", "0", "dodanych gier")
        self.steam_tile, self.steam_value = self.tile("STEAM", "0", "tytułów")
        self.epic_tile, self.epic_value = self.tile("EPIC GAMES", "0", "tytułów")
        self.gog_tile, self.gog_value = self.tile("GOG / LOKALNE", "0", "tytułów")
        self.favorite_tile, self.favorite_value = self.tile("ULUBIONE", "0", "wyróżnionych gier")
        for i, frame in enumerate([self.total_games_tile, self.steam_tile, self.epic_tile, self.gog_tile, self.favorite_tile]):
            tiles.addWidget(frame, 0, i)
        outer.addLayout(tiles)
        panel, layout = self.panel("QUICK LAUNCH", "Dwukrotnie kliknij grę, aby ją uruchomić.")
        self.quick_list = QListWidget(); self.quick_list.setMaximumHeight(260)
        self.quick_list.itemDoubleClicked.connect(self.launch_selected_quick)
        layout.addWidget(self.quick_list)
        buttons = QHBoxLayout()
        add = QPushButton("＋ Dodaj grę"); add.setObjectName("primary"); add.clicked.connect(self.add_game)
        launch = QPushButton("▶ Uruchom zaznaczoną"); launch.clicked.connect(self.launch_selected_quick)
        scan = QPushButton("Skanuj biblioteki"); scan.clicked.connect(self.auto_detect_games)
        buttons.addWidget(add); buttons.addWidget(launch); buttons.addWidget(scan); buttons.addStretch()
        layout.addLayout(buttons); outer.addWidget(panel)
        self.tabs.addTab(tab, "Dashboard")

    def build_library(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        panel, layout = self.panel("GAME LIBRARY", "Biblioteka gier, ulubione, okładki i szczegółowe statystyki.")
        controls = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Szukaj gry…")
        self.search.textChanged.connect(self.refresh_library)
        self.filter = QComboBox(); self.filter.addItems(["Wszystkie platformy", "Steam", "Epic Games", "GOG", "Lokalna"])
        self.filter.currentTextChanged.connect(self.refresh_library)
        self.favorites_only = QCheckBox("Tylko ulubione")
        self.favorites_only.stateChanged.connect(self.refresh_library)
        controls.addWidget(self.search, 1); controls.addWidget(self.filter); controls.addWidget(self.favorites_only)
        layout.addLayout(controls)
        self.game_list = QListWidget()
        self.game_list.itemSelectionChanged.connect(self.show_selected_details)
        layout.addWidget(self.game_list, 1)
        detail_row = QHBoxLayout()
        self.cover_label = QLabel("NOVA GAME ART")
        self.cover_label.setAlignment(Qt.AlignCenter)
        self.cover_label.setFixedSize(240, 135)
        self.cover_label.setStyleSheet("background:#0b1423;border:1px solid #284766;border-radius:9px;color:#6486aa;font-weight:800;")
        detail_row.addWidget(self.cover_label)
        self.details_label = QLabel("Wybierz grę, aby zobaczyć szczegóły.")
        self.details_label.setWordWrap(True)
        self.details_label.setMinimumWidth(300)
        self.details_label.setStyleSheet("color:#b6c8e4;padding:8px;")
        detail_row.addWidget(self.details_label, 1)
        artwork_buttons = QVBoxLayout()
        choose_cover = QPushButton("Wybierz własną okładkę")
        choose_cover.clicked.connect(self.choose_cover)
        self.download_cover_button = QPushButton("Pobierz grafikę Steam")
        self.download_cover_button.clicked.connect(self.download_steam_cover)
        self.favorite_button = QPushButton("☆ Dodaj do ulubionych")
        self.favorite_button.clicked.connect(self.toggle_favorite)
        artwork_buttons.addWidget(choose_cover)
        artwork_buttons.addWidget(self.download_cover_button)
        artwork_buttons.addWidget(self.favorite_button)
        artwork_buttons.addStretch()
        detail_row.addLayout(artwork_buttons)
        layout.addLayout(detail_row)
        row = QHBoxLayout()
        add = QPushButton("＋ Dodaj EXE"); add.setObjectName("primary"); add.clicked.connect(self.add_game)
        detect = QPushButton("Wykryj zainstalowane gry"); detect.clicked.connect(self.auto_detect_games)
        launch = QPushButton("▶ Uruchom"); launch.clicked.connect(self.launch_selected)
        remove = QPushButton("Usuń z biblioteki"); remove.setObjectName("danger"); remove.clicked.connect(self.remove_selected)
        row.addWidget(add); row.addWidget(detect); row.addWidget(launch); row.addWidget(remove); row.addStretch()
        layout.addLayout(row)
        outer.addWidget(panel)
        self.tabs.addTab(tab, "Biblioteka")

    def build_tools(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        split = QSplitter(Qt.Horizontal)
        left, left_layout = self.panel("GAME MANAGER", "Skanowanie, pliki i kopie zapasowe.")
        for label, fn in [
            ("Automatycznie wykryj gry Steam / Epic / GOG", self.auto_detect_games),
            ("Skanuj ręcznie foldery z plikami EXE", self.scan_locations),
            ("Otwórz folder wybranej gry", self.open_game_folder),
            ("Utwórz kopię zapasową profilu", self.backup_library),
            ("Odśwież statystyki systemu", self.refresh_system),
        ]:
            button = QPushButton(label); button.clicked.connect(fn); left_layout.addWidget(button)
        right, right_layout = self.panel("PERFORMANCE MONITOR", "Podstawowe informacje o komputerze.")
        self.cpu_label = QLabel("CPU: —")
        self.ram_label = QLabel("RAM: —")
        self.os_label = QLabel("System: " + platform.platform())
        for widget in [self.cpu_label, self.ram_label, self.os_label]:
            widget.setStyleSheet("color:#b6c8e4;padding:6px;"); right_layout.addWidget(widget)
        refresh = QPushButton("Odśwież dane systemowe"); refresh.clicked.connect(self.refresh_system)
        right_layout.addWidget(refresh); right_layout.addStretch()
        split.addWidget(left); split.addWidget(right)
        outer.addWidget(split)

        booster, booster_layout = self.panel(
            "NOVA GAME BOOSTER",
            "Bezpiecznie zmienia priorytet wyłącznie procesu uruchomionej gry. Nie wyłącza Defendera, zapory, usług ani procesów systemowych."
        )
        boost_row = QHBoxLayout()
        self.boost_priority = QComboBox()
        self.boost_priority.addItems(["Powyżej normalnego", "Wysoki"])
        activate = QPushButton("⚡ Aktywuj Game Booster"); activate.setObjectName("primary"); activate.clicked.connect(self.activate_game_booster)
        restore = QPushButton("Przywróć normalny priorytet"); restore.clicked.connect(self.restore_game_priority)
        self.boost_status = QLabel("BOOSTER: GOTOWY")
        self.boost_status.setStyleSheet("color:#7fcfff;font-weight:800;")
        boost_row.addWidget(self.boost_priority); boost_row.addWidget(activate); boost_row.addWidget(restore); boost_row.addWidget(self.boost_status, 1)
        booster_layout.addLayout(boost_row)
        outer.addWidget(booster)

        note = QLabel("Czas gry jest liczony na podstawie wykrytego procesu gry i jego procesów potomnych. Dokładność zależy od tego, czy launcher uruchamia grę jako osobny proces.")
        note.setWordWrap(True); note.setStyleSheet("color:#8296b8;")
        outer.addWidget(note)
        self.tabs.addTab(tab, "Narzędzia")

    def build_settings(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        panel, layout = self.panel("NOVA SETTINGS", "Dane aplikacji są przechowywane lokalnie na tym komputerze.")
        layout.addWidget(QLabel(f"Wersja: {APP_VERSION}"))
        layout.addWidget(QLabel(f"Aktywny profil: {self.active_profile_id}"))
        layout.addWidget(QLabel(f"Folder danych: {DATA_DIR}"))
        layout.addWidget(QLabel("Każdy profil ma własną bibliotekę i statystyki. Okładki są przechowywane lokalnie."))
        button = QPushButton("Otwórz folder danych"); button.clicked.connect(self.open_data_folder)
        layout.addWidget(button)
        outer.addWidget(panel); outer.addStretch()
        self.tabs.addTab(tab, "Ustawienia")

    def add_profile(self):
        name, accepted = QInputDialog.getText(self, "Nowy profil", "Nazwa profilu:")
        name = name.strip()
        if not accepted or not name:
            return
        profile_id = uuid.uuid4().hex[:12]
        self.profiles.append({"id": profile_id, "name": name})
        save_profiles(self.profiles)
        self.profile_combo.addItem(name, profile_id)
        self.profile_combo.setCurrentIndex(self.profile_combo.count() - 1)

    def switch_profile(self, combo_index):
        if combo_index < 0:
            return
        target_id = self.profile_combo.itemData(combo_index)
        if not target_id or target_id == self.active_profile_id:
            return
        if self.session:
            QMessageBox.warning(self, "Aktywna gra", "Zakończ śledzoną sesję przed zmianą profilu.")
            current = self.profile_combo.findData(self.active_profile_id)
            self.profile_combo.blockSignals(True)
            self.profile_combo.setCurrentIndex(current)
            self.profile_combo.blockSignals(False)
            return
        save_games(self.games, self.db_file)
        self.active_profile_id = target_id
        save_active_profile(target_id)
        self.db_file = profile_library_file(target_id)
        self.games = load_games(self.db_file)
        self.refresh_library()
        self.footer_text.setText(f"Aktywny profil: {self.profile_combo.currentText()}")

    def refresh_library(self, *_):
        query = self.search.text().casefold() if hasattr(self, "search") else ""
        store_filter = self.filter.currentText() if hasattr(self, "filter") else "Wszystkie platformy"
        favorites_only = self.favorites_only.isChecked() if hasattr(self, "favorites_only") else False
        if hasattr(self, "game_list"): self.game_list.clear()
        if hasattr(self, "quick_list"): self.quick_list.clear()
        for idx, game in enumerate(self.games):
            if query and query not in game.get("name", "").casefold(): continue
            if store_filter != "Wszystkie platformy" and game.get("store") != store_filter: continue
            if favorites_only and not game.get("favorite"): continue
            mark = " ★" if game.get("favorite") else ""
            label = f"{game.get('name','Unknown')}   •   {game.get('store','Lokalna')}{mark}"
            if hasattr(self, "game_list"):
                item = QListWidgetItem(label); item.setData(Qt.UserRole, idx)
                cover = game.get("cover_path")
                if cover and Path(cover).is_file():
                    icon = QPixmap(cover)
                    if not icon.isNull():
                        item.setIcon(QIcon(icon.scaled(72, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
                self.game_list.addItem(item)
            if hasattr(self, "quick_list"):
                quick_item = QListWidgetItem(label); quick_item.setData(Qt.UserRole, idx); self.quick_list.addItem(quick_item)
        self.total_games_value.setText(str(len(self.games)))
        self.steam_value.setText(str(sum(g.get("store") == "Steam" for g in self.games)))
        self.epic_value.setText(str(sum(g.get("store") == "Epic Games" for g in self.games)))
        self.gog_value.setText(str(sum(g.get("store") in ("GOG", "Lokalna") for g in self.games)))
        self.favorite_value.setText(str(sum(bool(g.get("favorite")) for g in self.games)))

    def add_game(self):
        dialog = AddGameDialog(self)
        if dialog.exec() != QDialog.Accepted: return
        game = dialog.result_data()
        if not game["path"] or not Path(game["path"]).is_file():
            QMessageBox.warning(self, "NOVA GAME TOOL", "Wskaż istniejący plik EXE gry.")
            return
        if any(game_identity(x) == game_identity(game) for x in self.games):
            QMessageBox.information(self, "NOVA GAME TOOL", "Ta gra jest już w bibliotece.")
            return
        game["install_dir"] = str(Path(game["path"]).parent)
        game["added"] = datetime.now().isoformat(timespec="seconds")
        self.games.append(game); save_games(self.games, self.db_file); self.refresh_library()
        self.footer_text.setText(f"Dodano: {game['name']}")

    def selected_game(self, widget=None):
        widget = widget or self.game_list
        item = widget.currentItem()
        if not item: return None
        idx = item.data(Qt.UserRole)
        return idx if isinstance(idx, int) and 0 <= idx < len(self.games) else None

    def auto_detect_games(self):
        try:
            detected = discover_installed_games()
        except Exception as exc:
            QMessageBox.critical(self, "Skanowanie bibliotek", f"Nie udało się odczytać manifestów launcherów:\n{exc}")
            return
        existing = {game_identity(game): game for game in self.games}
        added = 0
        updated = 0
        for raw in detected:
            game = normalize_game(raw)
            key = game_identity(game)
            if key in existing:
                current = existing[key]
                for field in ("install_dir", "launcher_uri", "appid"):
                    if game.get(field) and not current.get(field):
                        current[field] = game[field]
                        updated += 1
                if not current.get("path") and game.get("path"):
                    current["path"] = game["path"]
                current["detected"] = True
            else:
                game["added"] = datetime.now().isoformat(timespec="seconds")
                self.games.append(game)
                existing[key] = game
                added += 1
        save_games(self.games, self.db_file)
        self.refresh_library()
        QMessageBox.information(
            self, "Automatyczne wykrywanie",
            f"Znaleziono manifestów gier: {len(detected)}\nDodano do profilu: {added}\nZaktualizowano wpisy: {updated}\n\nSkaner odczytuje lokalne metadane Steam, Epic Games i GOG."
        )

    def launch_index(self, idx):
        if idx is None: return
        if self.session:
            self.update_session()
            if self.session:
                QMessageBox.information(self, "Aktywna sesja", "NOVA GAME TOOL śledzi jedną grę naraz. Zakończ poprzednią sesję przed uruchomieniem kolejnej.")
                return
        game = self.games[idx]
        path = Path(game.get("path") or "")
        install_dir = Path(game.get("install_dir") or (path.parent if game.get("path") else ""))
        process_pid = None
        try:
            use_launcher = game.get("store") in ("Steam", "Epic Games") and bool(game.get("launcher_uri"))
            if use_launcher:
                uri = game["launcher_uri"]
                if os.name == "nt":
                    os.startfile(uri)
                else:
                    QDesktopServices.openUrl(QUrl(uri))
            elif path.is_file():
                process = subprocess.Popen([str(path)], cwd=str(path.parent))
                process_pid = process.pid
            elif game.get("launcher_uri"):
                uri = game["launcher_uri"]
                if os.name == "nt":
                    os.startfile(uri)
                else:
                    QDesktopServices.openUrl(QUrl(uri))
            else:
                QMessageBox.warning(self, "Brak pliku gry", "Ten wpis nie ma pliku EXE ani komendy launchera. Wybierz plik gry lub ponownie wykryj bibliotekę.")
                return
            game["launch_count"] = int(game.get("launch_count", 0)) + 1
            game["last_played"] = datetime.now().isoformat(timespec="seconds")
            save_games(self.games, self.db_file)
            now = time.monotonic()
            self.session = {
                "game_index": idx,
                "game_identity": game_identity(game),
                "pids": {process_pid} if process_pid else set(),
                "install_dir": str(install_dir) if str(install_dir) != "." else "",
                "expected_path": str(path) if path.is_file() else "",
                "started_at": now,
                "last_accounted": now,
                "last_saved": now,
                "last_seen": None,
                "boost_enabled": False,
                "original_priorities": {}
            }
            self.refresh_library()
            self.footer_text.setText(f"Uruchomiono: {game['name']} — oczekiwanie na proces gry…")
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Błąd uruchamiania", str(exc))

    def launch_selected(self): self.launch_index(self.selected_game())
    def launch_selected_quick(self):
        item = self.quick_list.currentItem()
        if item: self.launch_index(item.data(Qt.UserRole))

    def _find_active_processes(self):
        if not self.session:
            return set()
        try:
            import psutil
        except ImportError:
            return set()
        session = self.session
        found = set()
        for pid in list(session["pids"]):
            try:
                proc = psutil.Process(pid)
                if proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE:
                    found.add(pid)
                    for child in proc.children(recursive=True):
                        found.add(child.pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        expected = str(session.get("expected_path") or "").casefold()
        install_dir = str(session.get("install_dir") or "").casefold().rstrip("\\/")
        for proc in psutil.process_iter(["pid", "exe"]):
            try:
                exe = (proc.info.get("exe") or "").casefold()
                if not exe:
                    continue
                match = bool(expected and os.path.normcase(exe) == os.path.normcase(expected))
                if install_dir and (exe.startswith(install_dir + os.sep.casefold()) or exe.startswith(install_dir + "/")):
                    match = True
                if match:
                    found.add(proc.info["pid"])
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        session["pids"].update(found)
        return found

    def update_session(self):
        if not self.session:
            return
        session = self.session
        now = time.monotonic()
        active_pids = self._find_active_processes()
        if active_pids:
            if session.get("last_seen") is None:
                # Start the clock when the actual game process first appears,
                # not when a launcher URI or splash screen was triggered.
                session["last_seen"] = now
                session["last_accounted"] = now
                session["last_saved"] = now
            else:
                session["last_seen"] = now
                elapsed = max(0.0, now - session["last_accounted"])
                idx = session["game_index"]
                if 0 <= idx < len(self.games) and elapsed:
                    game = self.games[idx]
                    game["total_seconds"] = float(game.get("total_seconds", int(game.get("total_minutes", 0)) * 60)) + elapsed
                    game["total_minutes"] = int(game["total_seconds"]) // 60
                session["last_accounted"] = now
                if now - session.get("last_saved", now) >= 15:
                    save_games(self.games, self.db_file)
                    session["last_saved"] = now
            if session.get("boost_enabled"):
                self._apply_boost_to_pids(active_pids)
            return
        started = now - session["started_at"]
        last_seen = session.get("last_seen")
        if (last_seen is not None and now - last_seen > 10) or (last_seen is None and started > 300):
            self.finish_session()

    def finish_session(self):
        if not self.session:
            return
        self.restore_game_priority(silent=True)
        save_games(self.games, self.db_file)
        self.session = None
        self.boost_status.setText("BOOSTER: GOTOWY")
        self.footer_text.setText("Sesja gry zakończona.")
        self.refresh_library()

    def closeEvent(self, event):
        if self.session:
            self.update_session()
            self.restore_game_priority(silent=True)
            self.session = None
        save_games(self.games, self.db_file)
        super().closeEvent(event)

    def remove_selected(self):
        idx = self.selected_game()
        if idx is None: return
        if self.session:
            self.update_session()
        if self.session and self.session["game_index"] == idx:
            QMessageBox.warning(self, "Aktywna sesja", "Nie można usunąć gry, której sesja jest obecnie śledzona.")
            return
        name = self.games[idx].get("name", "grę")
        if QMessageBox.question(self, "Usuń wpis", f"Czy usunąć {name} z biblioteki? Pliki gry nie zostaną usunięte.") == QMessageBox.Yes:
            self.games.pop(idx)
            if self.session and self.session["game_index"] > idx:
                self.session["game_index"] -= 1
            save_games(self.games, self.db_file)
            self.refresh_library()

    def show_selected_details(self):
        idx = self.selected_game()
        if idx is None:
            self.details_label.setText("Wybierz grę, aby zobaczyć szczegóły.")
            self.cover_label.setPixmap(QPixmap())
            self.cover_label.setText("NOVA GAME ART")
            return
        game = self.games[idx]
        seconds = int(game.get("total_seconds", int(game.get("total_minutes", 0)) * 60))
        location = game.get("install_dir") or game.get("path") or "Nieznana"
        self.details_label.setText(
            f"{game.get('name')}  •  {game.get('store')}\n"
            f"Uruchomienia: {game.get('launch_count', 0)}\n"
            f"Łączny czas: {format_playtime(seconds)}\n"
            f"Ostatnio grano: {game.get('last_played') or 'Nigdy'}\n"
            f"Instalacja: {location}"
        )
        cover_path = game.get("cover_path")
        pixmap = QPixmap(cover_path) if cover_path and Path(cover_path).is_file() else QPixmap()
        if pixmap.isNull():
            self.cover_label.setPixmap(QPixmap())
            self.cover_label.setText("NOVA GAME ART")
        else:
            self.cover_label.setText("")
            self.cover_label.setPixmap(pixmap.scaled(self.cover_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.favorite_button.setText("★ Usuń z ulubionych" if game.get("favorite") else "☆ Dodaj do ulubionych")
        self.download_cover_button.setEnabled(game.get("store") == "Steam" and bool(game.get("appid")))

    def _select_game_in_list(self, idx):
        for row in range(self.game_list.count()):
            item = self.game_list.item(row)
            if item.data(Qt.UserRole) == idx:
                self.game_list.setCurrentItem(item)
                self.show_selected_details()
                return
        self.show_selected_details()

    def toggle_favorite(self):
        idx = self.selected_game()
        if idx is None: return
        self.games[idx]["favorite"] = not bool(self.games[idx].get("favorite"))
        save_games(self.games, self.db_file)
        self.refresh_library()
        self._select_game_in_list(idx)

    def choose_cover(self):
        idx = self.selected_game()
        if idx is None: return
        source, _ = QFileDialog.getOpenFileName(
            self, "Wybierz okładkę gry", "", "Obrazy (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if not source:
            return
        try:
            suffix = Path(source).suffix.lower() or ".png"
            destination = COVER_DIR / f"{uuid.uuid4().hex}{suffix}"
            shutil.copy2(source, destination)
            self.games[idx]["cover_path"] = str(destination)
            save_games(self.games, self.db_file)
            self.refresh_library()
            self._select_game_in_list(idx)
        except OSError as exc:
            QMessageBox.critical(self, "Błąd okładki", str(exc))

    def download_steam_cover(self):
        idx = self.selected_game()
        if idx is None: return
        game = self.games[idx]
        appid = str(game.get("appid") or "")
        if not appid.isdigit():
            QMessageBox.information(self, "Okładka Steam", "Nie znaleziono Steam App ID dla tej gry.")
            return
        destination = COVER_DIR / f"steam_{appid}_header.jpg"
        identity = f"{self.active_profile_id}|{game_identity(game)}"
        url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"
        worker = CoverDownloadTask(identity, url, destination)
        worker.signals.finished.connect(self.cover_download_finished)
        self.threadpool.start(worker)
        self.download_cover_button.setEnabled(False)
        self.footer_text.setText(f"Pobieranie grafiki: {game.get('name')}…")

    def cover_download_finished(self, identity, path, error):
        self.download_cover_button.setEnabled(True)
        if not identity.startswith(f"{self.active_profile_id}|"):
            return
        key = identity.split("|", 1)[1]
        game = next((g for g in self.games if game_identity(g) == key), None)
        if error:
            QMessageBox.warning(self, "Okładka Steam", f"Nie udało się pobrać grafiki:\n{error}")
            return
        if game:
            index = self.games.index(game)
            game["cover_path"] = path
            save_games(self.games, self.db_file)
            self.refresh_library()
            self._select_game_in_list(index)
            self.footer_text.setText("Grafika gry zapisana lokalnie.")

    def scan_locations(self):
        candidates = []
        seen = set()
        for root in self._manual_scan_roots():
            try:
                for exe in root.rglob("*.exe"):
                    if any(word in exe.name.casefold() for word in EXCLUDED_EXE_WORDS):
                        continue
                    key = str(exe).casefold()
                    if key not in seen and not any(g.get("path", "").casefold() == key for g in self.games):
                        seen.add(key); candidates.append(exe)
                    if len(candidates) >= 300: break
            except (PermissionError, OSError):
                continue
            if len(candidates) >= 300: break
        if not candidates:
            QMessageBox.information(self, "Skanowanie", "Nie znaleziono nowych kandydatów EXE w typowych folderach.")
            return
        dialog = QDialog(self); dialog.setWindowTitle("Wyniki skanowania"); dialog.resize(700, 500)
        layout = QVBoxLayout(dialog); listing = QListWidget()
        for path in candidates: listing.addItem(str(path))
        layout.addWidget(QLabel(f"Znaleziono {len(candidates)} kandydatów. Wybierz plik gry:"))
        layout.addWidget(listing)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); layout.addWidget(buttons)
        if dialog.exec() == QDialog.Accepted and listing.currentItem():
            path = listing.currentItem().text()
            game = normalize_game({
                "name": Path(path).stem, "path": path, "install_dir": str(Path(path).parent),
                "store": guess_store(path), "added": datetime.now().isoformat(timespec="seconds"),
                "launch_count": 0, "last_played": None, "total_minutes": 0
            })
            if not any(game_identity(g) == game_identity(game) for g in self.games):
                self.games.append(game)
                save_games(self.games, self.db_file)
                self.refresh_library()

    def _manual_scan_roots(self):
        pf = Path(os.getenv("ProgramFiles", "C:/Program Files"))
        pfx = Path(os.getenv("ProgramFiles(x86)", "C:/Program Files (x86)"))
        return [
            pf / "Epic Games", pfx / "Epic Games",
            pf / "GOG Galaxy" / "Games", pfx / "GOG Galaxy" / "Games",
            pfx / "Steam" / "steamapps" / "common",
            pf / "Steam" / "steamapps" / "common",
        ]

    def open_game_folder(self):
        idx = self.selected_game()
        if idx is not None:
            folder = self.games[idx].get("install_dir") or (str(Path(self.games[idx]["path"]).parent) if self.games[idx].get("path") else "")
            if folder:
                self.open_path(Path(folder))
            else:
                QMessageBox.information(self, "Folder gry", "Brak znanej lokalizacji instalacji.")

    def open_data_folder(self):
        self.open_path(DATA_DIR)

    def open_path(self, path):
        try:
            if os.name == "nt": os.startfile(str(path))
            elif sys.platform == "darwin": subprocess.Popen(["open", str(path)])
            else: subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            QMessageBox.warning(self, "Nie można otworzyć folderu", str(exc))

    def backup_library(self):
        destination, _ = QFileDialog.getSaveFileName(
            self, "Zapisz kopię biblioteki", f"nova-game-library-{self.active_profile_id}.json", "JSON (*.json)"
        )
        if destination:
            try:
                Path(destination).write_text(json.dumps(self.games, ensure_ascii=False, indent=2), encoding="utf-8")
                QMessageBox.information(self, "Kopia zapasowa", "Zapisano kopię biblioteki profilu.")
            except OSError as exc:
                QMessageBox.critical(self, "Błąd kopii zapasowej", str(exc))

    def refresh_system(self):
        try:
            import psutil
            self.cpu_label.setText(f"CPU: {psutil.cpu_percent(interval=0.3)}%")
            memory = psutil.virtual_memory()
            self.ram_label.setText(f"RAM: {memory.percent}% użycia ({memory.used // (1024**3)} / {memory.total // (1024**3)} GB)")
        except ImportError:
            self.cpu_label.setText("CPU: zainstaluj pakiet psutil")
            self.ram_label.setText("RAM: zainstaluj pakiet psutil")

    def _apply_boost_to_pids(self, pids):
        try:
            import psutil
        except ImportError:
            return 0
        changed = 0
        if os.name == "nt":
            priority = psutil.HIGH_PRIORITY_CLASS if self.boost_priority.currentIndex() == 1 else psutil.ABOVE_NORMAL_PRIORITY_CLASS
        else:
            priority = psutil.ABOVE_NORMAL
        original = self.session.setdefault("original_priorities", {})
        for pid in pids:
            try:
                proc = psutil.Process(pid)
                key = str(pid)
                if key not in original:
                    original[key] = proc.nice()
                proc.nice(priority)
                changed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return changed

    def activate_game_booster(self):
        if not self.session:
            QMessageBox.information(self, "NOVA GAME BOOSTER", "Najpierw uruchom grę z NOVA GAME TOOL.")
            return
        pids = self._find_active_processes()
        if not pids:
            QMessageBox.information(self, "NOVA GAME BOOSTER", "Nie wykryto jeszcze procesu gry. Spróbuj ponownie po uruchomieniu gry.")
            return
        self.session["boost_enabled"] = True
        changed = self._apply_boost_to_pids(pids)
        if not changed:
            self.session["boost_enabled"] = False
            QMessageBox.warning(self, "NOVA GAME BOOSTER", "Windows odmówił zmiany priorytetu. Uruchom NOVA GAME TOOL z odpowiednimi uprawnieniami lub wybierz niższy priorytet.")
            return
        self.boost_status.setText(f"BOOSTER: AKTYWNY ({changed})")
        self.footer_text.setText("Game Booster zmienił priorytet wyłącznie procesu gry.")

    def restore_game_priority(self, silent=False):
        if not self.session:
            if not silent and hasattr(self, "boost_status"):
                self.boost_status.setText("BOOSTER: GOTOWY")
            return
        try:
            import psutil
        except ImportError:
            return
        original = self.session.get("original_priorities", {})
        restored = 0
        for pid_text, priority in list(original.items()):
            try:
                psutil.Process(int(pid_text)).nice(priority)
                restored += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, ValueError):
                continue
        self.session["original_priorities"] = {}
        self.session["boost_enabled"] = False
        if not silent:
            self.boost_status.setText("BOOSTER: PRZYWRÓCONO")
            self.footer_text.setText(f"Przywrócono priorytet procesów: {restored}")

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = NovaGameTool()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
