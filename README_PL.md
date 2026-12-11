# NOVA GAME TOOL 1.2 — ULTRA EDITION

NOVA GAME TOOL to desktopowy Gaming Center dla Windows z biblioteką Steam, Epic Games, GOG i lokalnych gier.

## Nowości w 1.2 ULTRA

### Automatyczne wykrywanie gier
- Steam: odczyt plików appmanifest oraz dodatkowych bibliotek z libraryfolders.vdf.
- Epic Games: odczyt lokalnych plików manifestów .item.
- GOG: odczyt plików goggame-*.info z folderów instalacyjnych.
- Wykryte gry są dodawane do bieżącego profilu bez modyfikowania plików launcherów.
- Skanowanie ręczne folderów EXE pozostaje dostępne.

### Okładki i grafiki
- Wybór własnej okładki z dysku.
- Pobranie grafiki nagłówkowej Steam dla gry z rozpoznanym Steam App ID.
- Grafiki są zapisywane lokalnie i pokazywane przy szczegółach gry oraz na liście.

### Dokładniejsze statystyki
- Śledzenie procesu gry i procesów potomnych przez psutil.
- Licznik uruchomień, ostatnia sesja oraz łączny czas w godzinach i minutach.
- Zegar sesji rozpoczyna naliczanie po wykryciu procesu gry, a nie w momencie kliknięcia przycisku uruchamiania.
- Pomiar nadal jest przybliżony: launchery i gry mogą tworzyć procesy pomocnicze lub używać niestandardowych procesów startowych.

### Profile gracza
- Możliwość tworzenia wielu lokalnych profili.
- Każdy profil przechowuje osobną bibliotekę, ulubione i statystyki.
- Istniejąca biblioteka z wersji 1.0/1.1 pozostaje w profilu Główny profil.

### Ulubione
- Oznaczanie gier gwiazdką.
- Filtr wyświetlający tylko ulubione.
- Licznik ulubionych na Dashboardzie.

### NOVA GAME BOOSTER
- Możliwość ustawienia priorytetu procesu gry na Powyżej normalnego lub Wysoki.
- Zapis i przywracanie poprzedniego priorytetu procesów.
- Booster działa tylko na wykryty proces uruchomionej gry.
- Nie wyłącza Windows Defender, zapory, usług systemowych ani procesów innych aplikacji.

## Funkcje zachowane z poprzednich wersji

- Ciemny interfejs NOVA CYBER.
- Ręczne dodawanie i uruchamianie plików EXE.
- Filtry Steam, Epic Games, GOG i Lokalna.
- Kopia zapasowa profilu do JSON.
- Monitoring CPU/RAM przez psutil.
- Lokalny zapis w %APPDATA%\\NOVA_GAME_TOOL.

## Wymagania

- Windows 10/11 64-bit.
- Python 3.10 lub nowszy do uruchamiania ze źródeł i budowania.
- Dostęp do internetu podczas instalowania zależności.
- Zainstalowane launchery są wymagane do uruchamiania tytułów przez ich URI.

## Uruchomienie ze źródeł

```bat
py -3 -m venv .venv
.venv\\Scripts\\activate
py -m pip install -r requirements.txt
py src\\main.py
```

## Budowanie lokalne — Windows

Uruchom `build_windows.bat`. Skrypt instaluje zależności budowania, sprawdza składnię i buduje aplikację przez PyInstaller.

Wynik:
- `dist\\NOVA GAME TOOL\\NOVA GAME TOOL.exe`
- `dist\\NOVA-GAME-TOOL-1.1-WINDOWS-x64.zip` (nazwa archiwum z lokalnego skryptu może być aktualizowana osobno).

Aplikacja używa trybu PyInstaller `onedir`: EXE musi pozostać razem z folderem `_internal` i plikami obok. Nie kopiuj samego EXE.

## Automatyczny build przez GitHub Actions

Workflow: `.github/workflows/build-windows.yml`.

Uruchamia się po pushu do głównej lub roboczej gałęzi wydania, pull requeście do main lub ręcznym uruchomieniu. Workflow:
1. Instaluje zależności.
2. Sprawdza składnię Python.
3. Uruchamia testy jednostkowe.
4. Buduje aplikację Windows x64.
5. Tworzy ZIP i publikuje artefakt Actions na 14 dni.

## Ograniczenia i prywatność

- Aplikacja nie loguje się do kont Steam, Epic ani GOG i nie zastępuje oficjalnych launcherów.
- Wykrywanie opiera się na lokalnych manifestach. Nie wszystkie wersje launcherów zapisują metadane w identyczny sposób.
- Część gier może wymagać ręcznego wskazania EXE lub uruchomienia z oficjalnego launchera.
- Grafika Steam jest pobierana z publicznego adresu CDN dla rozpoznanego App ID. Własne okładki pozostają lokalne.
- Statystyki są lokalne. Dokładność zależy od struktury procesów gry; nie ma synchronizacji z serwerami platform.
- Priorytet Wysoki może zwiększyć responsywność gry, ale na niektórych komputerach pogorszyć responsywność innych aplikacji. Używaj go ostrożnie. Zmiany są ograniczone do procesu gry i przywracane po zakończeniu sesji lub zamknięciu aplikacji, o ile proces jest dostępny.
- Zamknięcie NOVA GAME TOOL kończy śledzenie bieżącej sesji.
- Monitoring CPU/RAM jest podstawowy; temperatury GPU/CPU wymagają dodatkowych integracji.

## Pliki projektu

- `src/main.py` — aplikacja i interfejs.
- `src/game_services.py` — odczyt manifestów Steam, Epic i GOG.
- `tests/test_helpers.py` — testy helperów i manifestów.
- `requirements.txt` — zależności uruchomieniowe.
- `requirements-build.txt` — zależności do budowania EXE.
- `build_windows.bat` — lokalny build Windows.
- `.github/workflows/build-windows.yml` — automatyczny build CI.

