import sys, os, json, subprocess, time, platform
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QListWidgetItem, QFileDialog, QTabWidget,
    QFrame, QMessageBox, QLineEdit, QComboBox, QFormLayout, QSplitter,
    QDialog, QDialogButtonBox, QProgressBar, QGridLayout
)

APP_NAME = "NOVA GAME TOOL"
APP_VERSION = "1.0 ULTRA"
DATA_DIR = Path(os.getenv("APPDATA", str(Path.home()))) / "NOVA_GAME_TOOL"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = DATA_DIR / "library.json"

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
QProgressBar { background:#0b1423; border:1px solid #263d5c; border-radius:5px; text-align:center; }
QProgressBar::chunk { background:#0a9bcf; border-radius:4px; }
"""

def load_games():
    if DB_FILE.exists():
        try:
            data = json.loads(DB_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def save_games(games):
    DB_FILE.write_text(json.dumps(games, ensure_ascii=False, indent=2), encoding="utf-8")

def guess_store(path):
    p = str(path).lower()
    if "steamapps" in p or "steam" in p: return "Steam"
    if "epic games" in p or "epic" in p: return "Epic Games"
    if "gog galaxy" in p or "gog" in p: return "GOG"
    return "Lokalna"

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
        p, _ = QFileDialog.getOpenFileName(self, "Wybierz plik gry", "", "Programy (*.exe)")
        if p:
            self.path.setText(p)
            if not self.name.text().strip(): self.name.setText(Path(p).stem)
            if self.store.currentText() == "Automatycznie":
                self.store.setCurrentText(guess_store(p))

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
        self.started_at = None
        self.active_game = None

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
        footer.addWidget(QLabel("v1.0 ULTRA"))
        root.addLayout(footer)

        self.refresh_library()
        self.timer = QTimer(self); self.timer.timeout.connect(self.update_session); self.timer.start(60000)

    def panel(self, title, desc=None):
        f = QFrame(); f.setObjectName("panel")
        l = QVBoxLayout(f)
        h = QLabel(title); h.setStyleSheet("font-size:16px;font-weight:800;color:#62d7ff;")
        l.addWidget(h)
        if desc:
            d = QLabel(desc); d.setWordWrap(True); d.setStyleSheet("color:#8ea2c2;")
            l.addWidget(d)
        return f, l

    def tile(self, title, value, detail):
        f = QFrame(); f.setObjectName("tile")
        l = QVBoxLayout(f)
        t = QLabel(title); t.setStyleSheet("color:#8da4c6;font-size:10px;font-weight:700;")
        v = QLabel(value); v.setStyleSheet("color:#62d7ff;font-size:23px;font-weight:900;")
        d = QLabel(detail); d.setStyleSheet("color:#8296b8;font-size:10px;")
        l.addWidget(t); l.addWidget(v); l.addWidget(d)
        return f, v

    def build_dashboard(self):
        tab = QWidget(); outer = QVBoxLayout(tab); outer.setSpacing(12)
        tiles = QGridLayout()
        self.total_games_tile, self.total_games_value = self.tile("BIBLIOTEKA", "0", "dodanych gier")
        self.steam_tile, self.steam_value = self.tile("STEAM", "0", "tytułów")
        self.epic_tile, self.epic_value = self.tile("EPIC GAMES", "0", "tytułów")
        self.gog_tile, self.gog_value = self.tile("GOG / LOKALNE", "0", "tytułów")
        for i, f in enumerate([self.total_games_tile, self.steam_tile, self.epic_tile, self.gog_tile]):
            tiles.addWidget(f, 0, i)
        outer.addLayout(tiles)
        panel, pl = self.panel("QUICK LAUNCH", "Wybierz grę z biblioteki, aby uruchomić ją bezpośrednio.")
        self.quick_list = QListWidget(); self.quick_list.setMaximumHeight(210)
        self.quick_list.itemDoubleClicked.connect(self.launch_selected_quick)
        pl.addWidget(self.quick_list)
        buttons = QHBoxLayout()
        add = QPushButton("＋ Dodaj grę"); add.setObjectName("primary"); add.clicked.connect(self.add_game)
        launch = QPushButton("▶ Uruchom zaznaczoną"); launch.clicked.connect(self.launch_selected_quick)
        buttons.addWidget(add); buttons.addWidget(launch); buttons.addStretch()
        pl.addLayout(buttons); outer.addWidget(panel)
        self.tabs.addTab(tab, "Dashboard")

    def build_library(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        panel, pl = self.panel("GAME LIBRARY", "Twoja kolekcja gier z różnych platform i lokalnych instalacji.")
        controls = QHBoxLayout()
        self.search = QLineEdit(); self.search.setPlaceholderText("Szukaj gry…")
        self.search.textChanged.connect(self.refresh_library)
        self.filter = QComboBox(); self.filter.addItems(["Wszystkie platformy", "Steam", "Epic Games", "GOG", "Lokalna"])
        self.filter.currentTextChanged.connect(self.refresh_library)
        controls.addWidget(self.search, 1); controls.addWidget(self.filter)
        pl.addLayout(controls)
        self.game_list = QListWidget()
        self.game_list.itemSelectionChanged.connect(self.show_selected_details)
        pl.addWidget(self.game_list, 1)
        row = QHBoxLayout()
        add = QPushButton("＋ Dodaj EXE"); add.setObjectName("primary"); add.clicked.connect(self.add_game)
        launch = QPushButton("▶ Uruchom"); launch.clicked.connect(self.launch_selected)
        remove = QPushButton("Usuń z biblioteki"); remove.setObjectName("danger"); remove.clicked.connect(self.remove_selected)
        row.addWidget(add); row.addWidget(launch); row.addWidget(remove); row.addStretch()
        pl.addLayout(row)
        outer.addWidget(panel)
        self.tabs.addTab(tab, "Biblioteka")

    def build_tools(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        split = QSplitter(Qt.Horizontal)
        left, ll = self.panel("GAME MANAGER", "Narzędzia zarządzania kolekcją.")
        for label, fn in [
            ("Skanuj typowe lokalizacje", self.scan_locations),
            ("Otwórz folder wybranej gry", self.open_game_folder),
            ("Utwórz kopię konfiguracji biblioteki", self.backup_library),
            ("Odśwież statystyki", self.refresh_library),
        ]:
            b = QPushButton(label); b.clicked.connect(fn); ll.addWidget(b)
        right, rl = self.panel("PERFORMANCE MONITOR", "Podstawowe informacje o systemie. Odczyty są orientacyjne.")
        self.cpu_label = QLabel("CPU: —")
        self.ram_label = QLabel("RAM: —")
        self.os_label = QLabel("System: " + platform.platform())
        for w in [self.cpu_label, self.ram_label, self.os_label]:
            w.setStyleSheet("color:#b6c8e4;padding:6px;"); rl.addWidget(w)
        refresh = QPushButton("Odśwież dane systemowe"); refresh.clicked.connect(self.refresh_system)
        rl.addWidget(refresh); rl.addStretch()
        split.addWidget(left); split.addWidget(right)
        outer.addWidget(split)
        note = QLabel("Uwaga: monitoring sprzętu w tej wersji jest podstawowy. Temperatury GPU/CPU i zaawansowane metryki wymagają osobnych integracji.")
        note.setWordWrap(True); note.setStyleSheet("color:#8296b8;")
        outer.addWidget(note)
        self.tabs.addTab(tab, "Narzędzia")

    def build_settings(self):
        tab = QWidget(); outer = QVBoxLayout(tab)
        p, l = self.panel("NOVA SETTINGS", "Ustawienia aplikacji i informacje o danych.")
        l.addWidget(QLabel(f"Wersja: {APP_VERSION}"))
        l.addWidget(QLabel(f"Folder danych: {DATA_DIR}"))
        l.addWidget(QLabel("Biblioteka jest przechowywana lokalnie w pliku library.json."))
        b = QPushButton("Otwórz folder danych"); b.clicked.connect(lambda: os.startfile(str(DATA_DIR)) if os.name == "nt" else None)
        l.addWidget(b)
        outer.addWidget(p); outer.addStretch()
        self.tabs.addTab(tab, "Ustawienia")

    def refresh_library(self, *_):
        query = self.search.text().lower() if hasattr(self, "search") else ""
        flt = self.filter.currentText() if hasattr(self, "filter") else "Wszystkie platformy"
        if hasattr(self, "game_list"): self.game_list.clear()
        if hasattr(self, "quick_list"): self.quick_list.clear()
        shown = []
        for idx, g in enumerate(self.games):
            if query and query not in g.get("name", "").lower(): continue
            if flt != "Wszystkie platformy" and g.get("store") != flt: continue
            shown.append((idx, g))
            label = f"{g.get('name','Unknown')}   •   {g.get('store','Lokalna')}"
            if hasattr(self, "game_list"):
                item = QListWidgetItem(label); item.setData(Qt.UserRole, idx); self.game_list.addItem(item)
            if hasattr(self, "quick_list"):
                qitem = QListWidgetItem(label); qitem.setData(Qt.UserRole, idx); self.quick_list.addItem(qitem)
        self.total_games_value.setText(str(len(self.games)))
        self.steam_value.setText(str(sum(g.get("store") == "Steam" for g in self.games)))
        self.epic_value.setText(str(sum(g.get("store") == "Epic Games" for g in self.games)))
        self.gog_value.setText(str(sum(g.get("store") in ("GOG", "Lokalna") for g in self.games)))

    def add_game(self):
        d = AddGameDialog(self)
        if d.exec() != QDialog.Accepted: return
        g = d.result_data()
        if not g["path"] or not Path(g["path"]).is_file():
            QMessageBox.warning(self, "NOVA GAME TOOL", "Wskaż istniejący plik EXE gry.")
            return
        if any(x.get("path", "").lower() == g["path"].lower() for x in self.games):
            QMessageBox.information(self, "NOVA GAME TOOL", "Ta gra jest już w bibliotece.")
            return
        self.games.append(g); save_games(self.games); self.refresh_library()
        self.footer_text.setText(f"Dodano: {g['name']}")

    def selected_game(self, widget=None):
        widget = widget or self.game_list
        item = widget.currentItem()
        if not item: return None
        idx = item.data(Qt.UserRole)
        return idx if isinstance(idx, int) and 0 <= idx < len(self.games) else None

    def launch_index(self, idx):
        if idx is None: return
        g = self.games[idx]; path = g.get("path", "")
        if not Path(path).is_file():
            QMessageBox.warning(self, "Nie znaleziono gry", f"Plik nie istnieje:\n{path}\n\nMożesz usunąć wpis i dodać poprawną ścieżkę.")
            return
        try:
            subprocess.Popen([path], cwd=str(Path(path).parent))
            g["launch_count"] = int(g.get("launch_count", 0)) + 1
            g["last_played"] = datetime.now().isoformat(timespec="minutes")
            save_games(self.games); self.refresh_library()
            self.footer_text.setText(f"Uruchomiono: {g['name']}")
            self.started_at = time.time(); self.active_game = idx
        except Exception as e:
            QMessageBox.critical(self, "Błąd uruchamiania", str(e))

    def launch_selected(self): self.launch_index(self.selected_game())
    def launch_selected_quick(self):
        item = self.quick_list.currentItem()
        if item: self.launch_index(item.data(Qt.UserRole))

    def remove_selected(self):
        idx = self.selected_game()
        if idx is None: return
        name = self.games[idx].get("name", "grę")
        if QMessageBox.question(self, "Usuń wpis", f"Czy usunąć {name} z biblioteki? Pliki gry nie zostaną usunięte.") == QMessageBox.Yes:
            self.games.pop(idx); save_games(self.games); self.refresh_library()

    def show_selected_details(self):
        idx = self.selected_game()
        if idx is not None:
            g = self.games[idx]
            self.footer_text.setText(f"{g['name']} • {g.get('store')} • Uruchomienia: {g.get('launch_count',0)}")

    def scan_locations(self):
        # Safe discovery: scans only known common folders for game executable candidates;
        # user confirms each candidate before adding. It does not modify installations.
        candidates = []
        home = Path.home()
        roots = [
            Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Epic Games",
            Path(os.getenv("ProgramFiles", "C:/Program Files")) / "GOG Galaxy" / "Games",
            Path("C:/Program Files (x86)/Steam/steamapps/common"),
            Path("C:/Program Files/Steam/steamapps/common"),
        ]
        for root in roots:
            if root.exists():
                try:
                    for exe in root.glob("**/*.exe"):
                        if any(x in exe.name.lower() for x in ["unins", "setup", "crash", "helper", "redist"]): continue
                        candidates.append(exe)
                        if len(candidates) >= 150: break
                except (PermissionError, OSError): pass
        if not candidates:
            QMessageBox.information(self, "Skanowanie", "Nie znaleziono plików EXE w typowych folderach Steam, Epic i GOG. Możesz dodać grę ręcznie.")
            return
        dlg = QDialog(self); dlg.setWindowTitle("Wyniki skanowania"); dlg.resize(650, 480)
        lay = QVBoxLayout(dlg); lst = QListWidget()
        for p in candidates: lst.addItem(str(p))
        lay.addWidget(QLabel(f"Znaleziono {len(candidates)} kandydatów. Wybierz plik wykonywalny gry:"))
        lay.addWidget(lst)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept); buttons.rejected.connect(dlg.reject); lay.addWidget(buttons)
        if dlg.exec() == QDialog.Accepted and lst.currentItem():
            path = lst.currentItem().text()
            if not any(g.get("path","").lower() == path.lower() for g in self.games):
                self.games.append({"name":Path(path).stem, "path":path, "store":guess_store(path),
                    "added":datetime.now().isoformat(timespec="seconds"), "launch_count":0,
                    "last_played":None, "total_minutes":0})
                save_games(self.games); self.refresh_library()

    def open_game_folder(self):
        idx = self.selected_game()
        if idx is None: return
        folder = str(Path(self.games[idx]["path"]).parent)
        if os.name == "nt": os.startfile(folder)

    def backup_library(self):
        dest, _ = QFileDialog.getSaveFileName(self, "Zapisz kopię biblioteki", "nova-game-library-backup.json", "JSON (*.json)")
        if dest:
            Path(dest).write_text(json.dumps(self.games, ensure_ascii=False, indent=2), encoding="utf-8")
            QMessageBox.information(self, "Kopia zapasowa", "Zapisano kopię biblioteki.")

    def refresh_system(self):
        try:
            import psutil
            self.cpu_label.setText(f"CPU: {psutil.cpu_percent(interval=0.4)}%")
            mem = psutil.virtual_memory()
            self.ram_label.setText(f"RAM: {mem.percent}% użycia ({mem.used // (1024**3)} / {mem.total // (1024**3)} GB)")
        except ImportError:
            self.cpu_label.setText("CPU: zainstaluj opcjonalny pakiet psutil")
            self.ram_label.setText("RAM: zainstaluj opcjonalny pakiet psutil")

    def update_session(self):
        if self.started_at and self.active_game is not None:
            elapsed = int((time.time() - self.started_at) / 60)
            if elapsed >= 1:
                self.games[self.active_game]["total_minutes"] = int(self.games[self.active_game].get("total_minutes", 0)) + elapsed
                self.started_at = time.time()
                save_games(self.games)

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    w = NovaGameTool()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
