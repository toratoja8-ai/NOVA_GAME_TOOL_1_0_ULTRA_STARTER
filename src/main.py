import sys, os, json, subprocess, time, platform
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QListWidgetItem, QFileDialog, QTabWidget,
    QFrame, QMessageBox, QLineEdit, QComboBox, QFormLayout, QSplitter,
    QDialog, QDialogButtonBox, QGridLayout
)

APP_NAME = "NOVA GAME TOOL"
APP_VERSION = "1.1 ULTRA"
DATA_DIR = Path(os.getenv("APPDATA") or Path.home()) / "NOVA_GAME_TOOL"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = DATA_DIR / "library.json"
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
"""

def load_games():
    if not DB_FILE.exists():
        return []
    try:
        data = json.loads(DB_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []

def save_games(games):
    temp = DB_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(games, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(DB_FILE)

def guess_store(path):
    p = str(path).lower().replace("\\", "/")
    if "steamapps" in p or "/steam/" in p: return "Steam"
    if "epic games" in p or "/epic/" in p: return "Epic Games"
    if "gog galaxy" in p or "/gog/" in p: return "GOG"
    return "Lokalna"

def steam_library_roots():
    roots = set()
    candidates = [
        Path(os.getenv("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam",
        Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Steam",
        Path("C:/Steam"),
    ]
    for base in candidates:
        if (base / "steamapps").is_dir():
            roots.add(base / "steamapps" / "common")
            vdf = base / "steamapps" / "libraryfolders.vdf"
            if vdf.is_file():
                try:
                    import re
                    text = vdf.read_text(encoding="utf-8", errors="ignore")
                    for raw in re.findall(r'"path"\s+"([^"]+)"', text):
                        library = Path(raw.replace("\\\\", "\\"))
                        roots.add(library / "steamapps" / "common")
                except OSError:
                    pass
    return roots

def discovery_roots():
    roots = set(steam_library_roots())
    pf = Path(os.getenv("ProgramFiles", "C:/Program Files"))
    pfx = Path(os.getenv("ProgramFiles(x86)", "C:/Program Files (x86)"))
    local = Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData/Local")))
    roots.update({
        pf / "Epic Games", pfx / "Epic Games",
        pf / "GOG Galaxy" / "Games", pfx / "GOG Galaxy" / "Games",
        local / "GOG.com" / "Galaxy" / "Games",
    })
    return [p for p in roots if p.is_dir()]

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
        return {"name": self.name.text().strip() or Path(path).stem,
                "path": path, "store": store, "added": datetime.now().isoformat(timespec="seconds"),
                "launch_count": 0, "last_played": None, "total_minutes": 0}

class NovaGameTool(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1200, 780)
        self.setMinimumSize(960, 650)
        self.games = load_games()
        self.session = None
        self.session_timer = QTimer(self)
        self.session_timer.timeout.connect(self.update_session)
        self.session_timer.start(15000)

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
        footer.addWidget(QLabel("v1.1 ULTRA"))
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
        for i, frame in enumerate([self.total_games_tile, self.steam_tile, self.epic_tile, self.gog_tile]):
            tiles.addWidget(frame, 0, i)
        outer.addLayout(tiles)
        panel, layout = self.panel("QUICK LAUNCH", "Wybierz grę z biblioteki, aby uruchomić ją bezpośrednio.")
        self.quick_list = QListWidget(); self.quick_list.setMaximumHeight(210)
        self.quick_list.itemDoubleClicked.connect(self.launch_selected_quick)
        layout.addWidget(self.quick_list)
        buttons = QHBoxLayout()
        add = QPushButton("＋ Dodaj grę"); add.setObjectName("primary"); add.clicked.connect(self.add_game)
        launch = QPushButton("▶ Uruchom zaznaczoną"); launch.clicked.connect(self.launch_selected_quick)
        buttons.addWidget(add); buttons.addWidget(launch); buttons.addStretch()
        layout.addLayout(buttons); outer.addWidget(panel)
        self.tabs.addTab(tab, "Dashboard")

    def build_library(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        panel, layout = self.panel("GAME LIBRARY", "Twoja kolekcja gier z różnych platform i lokalnych instalacji.")
        controls = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Szukaj gry…")
        self.search.textChanged.connect(self.refresh_library)
        self.filter = QComboBox(); self.filter.addItems(["Wszystkie platformy", "Steam", "Epic Games", "GOG", "Lokalna"])
        self.filter.currentTextChanged.connect(self.refresh_library)
        controls.addWidget(self.search, 1); controls.addWidget(self.filter)
        layout.addLayout(controls)
        self.game_list = QListWidget()
        self.game_list.itemSelectionChanged.connect(self.show_selected_details)
        layout.addWidget(self.game_list, 1)
        row = QHBoxLayout()
        add = QPushButton("＋ Dodaj EXE"); add.setObjectName("primary"); add.clicked.connect(self.add_game)
        launch = QPushButton("▶ Uruchom"); launch.clicked.connect(self.launch_selected)
        remove = QPushButton("Usuń z biblioteki"); remove.setObjectName("danger"); remove.clicked.connect(self.remove_selected)
        row.addWidget(add); row.addWidget(launch); row.addWidget(remove); row.addStretch()
        layout.addLayout(row)
        outer.addWidget(panel)
        self.tabs.addTab(tab, "Biblioteka")

    def build_tools(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        split = QSplitter(Qt.Horizontal)
        left, left_layout = self.panel("GAME MANAGER", "Narzędzia zarządzania kolekcją.")
        for label, fn in [
            ("Skanuj lokalizacje Steam / Epic / GOG", self.scan_locations),
            ("Otwórz folder wybranej gry", self.open_game_folder),
            ("Utwórz kopię konfiguracji biblioteki", self.backup_library),
            ("Odśwież statystyki", self.refresh_library),
        ]:
            button = QPushButton(label); button.clicked.connect(fn); left_layout.addWidget(button)
        right, right_layout = self.panel("PERFORMANCE MONITOR", "Podstawowe informacje o systemie. Odczyty są orientacyjne.")
        self.cpu_label = QLabel("CPU: —")
        self.ram_label = QLabel("RAM: —")
        self.os_label = QLabel("System: " + platform.platform())
        for widget in [self.cpu_label, self.ram_label, self.os_label]:
            widget.setStyleSheet("color:#b6c8e4;padding:6px;"); right_layout.addWidget(widget)
        refresh = QPushButton("Odśwież dane systemowe"); refresh.clicked.connect(self.refresh_system)
        right_layout.addWidget(refresh); right_layout.addStretch()
        split.addWidget(left); split.addWidget(right)
        outer.addWidget(split)
        note = QLabel("Monitoring sprzętu w tej wersji jest podstawowy. Temperatury GPU/CPU wymagają dodatkowych integracji.")
        note.setWordWrap(True); note.setStyleSheet("color:#8296b8;")
        outer.addWidget(note)
        self.tabs.addTab(tab, "Narzędzia")

    def build_settings(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        panel, layout = self.panel("NOVA SETTINGS", "Ustawienia aplikacji i informacje o danych.")
        layout.addWidget(QLabel(f"Wersja: {APP_VERSION}"))
        layout.addWidget(QLabel(f"Folder danych: {DATA_DIR}"))
        layout.addWidget(QLabel("Biblioteka jest przechowywana lokalnie w pliku library.json."))
        button = QPushButton("Otwórz folder danych"); button.clicked.connect(self.open_data_folder)
        layout.addWidget(button)
        outer.addWidget(panel); outer.addStretch()
        self.tabs.addTab(tab, "Ustawienia")

    def refresh_library(self, *_):
        query = self.search.text().casefold() if hasattr(self, "search") else ""
        store_filter = self.filter.currentText() if hasattr(self, "filter") else "Wszystkie platformy"
        if hasattr(self, "game_list"): self.game_list.clear()
        if hasattr(self, "quick_list"): self.quick_list.clear()
        for idx, game in enumerate(self.games):
            if query and query not in game.get("name", "").casefold(): continue
            if store_filter != "Wszystkie platformy" and game.get("store") != store_filter: continue
            label = f"{game.get('name','Unknown')}   •   {game.get('store','Lokalna')}"
            if hasattr(self, "game_list"):
                item = QListWidgetItem(label); item.setData(Qt.UserRole, idx); self.game_list.addItem(item)
            if hasattr(self, "quick_list"):
                quick_item = QListWidgetItem(label); quick_item.setData(Qt.UserRole, idx); self.quick_list.addItem(quick_item)
        self.total_games_value.setText(str(len(self.games)))
        self.steam_value.setText(str(sum(g.get("store") == "Steam" for g in self.games)))
        self.epic_value.setText(str(sum(g.get("store") == "Epic Games" for g in self.games)))
        self.gog_value.setText(str(sum(g.get("store") in ("GOG", "Lokalna") for g in self.games)))

    def add_game(self):
        dialog = AddGameDialog(self)
        if dialog.exec() != QDialog.Accepted: return
        game = dialog.result_data()
        if not game["path"] or not Path(game["path"]).is_file():
            QMessageBox.warning(self, "NOVA GAME TOOL", "Wskaż istniejący plik EXE gry.")
            return
        if any(x.get("path", "").casefold() == game["path"].casefold() for x in self.games):
            QMessageBox.information(self, "NOVA GAME TOOL", "Ta gra jest już w bibliotece.")
            return
        self.games.append(game); save_games(self.games); self.refresh_library()
        self.footer_text.setText(f"Dodano: {game['name']}")

    def selected_game(self, widget=None):
        widget = widget or self.game_list
        item = widget.currentItem()
        if not item: return None
        idx = item.data(Qt.UserRole)
        return idx if isinstance(idx, int) and 0 <= idx < len(self.games) else None

    def launch_index(self, idx):
        if idx is None: return
        if self.session:
            self.update_session()
            if self.session:
                QMessageBox.information(
                    self, "Aktywna sesja",
                    "NOVA GAME TOOL śledzi jedną sesję naraz. Zakończ aktualnie śledzoną grę przed uruchomieniem kolejnej z tego launchera."
                )
                return
        game = self.games[idx]
        path = Path(game.get("path", ""))
        if not path.is_file():
            QMessageBox.warning(self, "Nie znaleziono gry", f"Plik nie istnieje:\n{path}\n\nPopraw wpis w bibliotece.")
            return
        try:
            process = subprocess.Popen([str(path)], cwd=str(path.parent))
            game["launch_count"] = int(game.get("launch_count", 0)) + 1
            game["last_played"] = datetime.now().isoformat(timespec="minutes")
            save_games(self.games); self.refresh_library()
            self.session = {"game_index": idx, "process": process, "last_accounted": time.monotonic()}
            self.footer_text.setText(f"Uruchomiono: {game['name']}")
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Błąd uruchamiania", str(exc))

    def launch_selected(self): self.launch_index(self.selected_game())
    def launch_selected_quick(self):
        item = self.quick_list.currentItem()
        if item: self.launch_index(item.data(Qt.UserRole))

    def update_session(self):
        if not self.session:
            return
        proc = self.session["process"]
        now = time.monotonic()
        elapsed = int((now - self.session["last_accounted"]) // 60)
        if elapsed:
            idx = self.session["game_index"]
            if 0 <= idx < len(self.games):
                self.games[idx]["total_minutes"] = int(self.games[idx].get("total_minutes", 0)) + elapsed
                save_games(self.games)
            self.session["last_accounted"] += elapsed * 60
        if proc.poll() is not None:
            # Include the final partial minute only once.
            idx = self.session["game_index"]
            remaining = int((now - self.session["last_accounted"]) // 60)
            if 0 <= idx < len(self.games) and remaining:
                self.games[idx]["total_minutes"] = int(self.games[idx].get("total_minutes", 0)) + remaining
                save_games(self.games)
            self.session = None
            self.footer_text.setText("Sesja gry zakończona.")

    def closeEvent(self, event):
        self.update_session()
        self.session = None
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
            save_games(self.games)
            self.refresh_library()

    def show_selected_details(self):
        idx = self.selected_game()
        if idx is not None:
            game = self.games[idx]
            self.footer_text.setText(f"{game['name']} • {game.get('store')} • Uruchomienia: {game.get('launch_count',0)} • Czas: {game.get('total_minutes',0)} min")

    def scan_locations(self):
        candidates = []
        seen = set()
        for root in discovery_roots():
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
            QMessageBox.information(self, "Skanowanie", "Nie znaleziono nowych kandydatów EXE w wykrytych lokalizacjach.")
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
            self.games.append({"name": Path(path).stem, "path": path, "store": guess_store(path),
                "added": datetime.now().isoformat(timespec="seconds"), "launch_count": 0,
                "last_played": None, "total_minutes": 0})
            save_games(self.games); self.refresh_library()

    def open_game_folder(self):
        idx = self.selected_game()
        if idx is not None:
            self.open_path(Path(self.games[idx]["path"]).parent)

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
        destination, _ = QFileDialog.getSaveFileName(self, "Zapisz kopię biblioteki", "nova-game-library-backup.json", "JSON (*.json)")
        if destination:
            try:
                Path(destination).write_text(json.dumps(self.games, ensure_ascii=False, indent=2), encoding="utf-8")
                QMessageBox.information(self, "Kopia zapasowa", "Zapisano kopię biblioteki.")
            except OSError as exc:
                QMessageBox.critical(self, "Błąd kopii zapasowej", str(exc))

    def refresh_system(self):
        try:
            import psutil
            self.cpu_label.setText(f"CPU: {psutil.cpu_percent(interval=0.4)}%")
            memory = psutil.virtual_memory()
            self.ram_label.setText(f"RAM: {memory.percent}% użycia ({memory.used // (1024**3)} / {memory.total // (1024**3)} GB)")
        except ImportError:
            self.cpu_label.setText("CPU: zainstaluj pakiet psutil")
            self.ram_label.setText("RAM: zainstaluj pakiet psutil")

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = NovaGameTool()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
