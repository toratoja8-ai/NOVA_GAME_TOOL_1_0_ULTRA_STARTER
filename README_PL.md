# NOVA GAME TOOL 1.1 — ULTRA EDITION

NOVA GAME TOOL to desktopowy Gaming Center dla Windows. Wersja 1.1 rozwija prototyp 1.0, zachowując lokalną bibliotekę gier i prosty launcher.

## Funkcje

- Ciemny interfejs NOVA CYBER.
- Lokalna biblioteka gier zapisywana w `%APPDATA%\\NOVA_GAME_TOOL\\library.json`.
- Ręczne dodawanie i uruchamianie plików EXE.
- Filtry: Steam, Epic Games, GOG i gry lokalne.
- Skanowanie typowych folderów Steam, Epic i GOG.
- Odczyt lokalizacji dodatkowych bibliotek Steam z pliku `libraryfolders.vdf`.
- Wybór konkretnego pliku EXE z listy skanera — skaner niczego sam nie instaluje ani nie usuwa.
- Licznik uruchomień, data ostatniego uruchomienia i przybliżony czas sesji.
- Eksport kopii biblioteki do pliku JSON.
- Podstawowy monitoring CPU/RAM przez psutil.
- Automatyczny build Windows w GitHub Actions.

## Wymagania

- Windows 10/11 64-bit.
- Python 3.10 lub nowszy do uruchamiania ze źródeł i budowania.
- Dostęp do internetu podczas instalowania zależności.

## Uruchomienie ze źródeł

```bat
py -3 -m venv .venv
.venv\\Scripts\\activate
py -m pip install -r requirements.txt
py src\\main.py
```

## Budowanie lokalne — Windows

Kliknij dwukrotnie `build_windows.bat`. Skrypt zainstaluje zależności budowania, sprawdzi składnię i zbuduje aplikację.

Wyniki:
- `dist\\NOVA GAME TOOL\\NOVA GAME TOOL.exe` — plik uruchomieniowy.
- `dist\\NOVA-GAME-TOOL-1.1-WINDOWS-x64.zip` — przenośna paczka.

To build typu **onedir**: EXE musi pozostać razem z folderem `_internal` i pozostałymi plikami obok. Nie kopiuj samego pliku EXE.

## Automatyczny build przez GitHub Actions

Workflow: `.github/workflows/build-windows.yml`.

Uruchamia się po:
- pushu do `main` lub `nova-game-tool-1.1-ultra`,
- pull requeście kierowanym do `main`,
- ręcznym uruchomieniu przez zakładkę Actions.

Po udanym buildzie pobierz artefakt `NOVA-GAME-TOOL-1.1-WINDOWS-x64 z danego uruchomienia workflow. Artefakt jest przechowywany przez 14 dni.

## Ważne ograniczenia

- Aplikacja nie loguje się do Steam, Epic Games ani GOG i nie zastępuje ich oficjalnych klientów.
- W tej wersji integracja platform polega na wykrywaniu wybranych folderów, katalogowaniu ścieżek i uruchamianiu lokalnego EXE.
- Aktualizacje gier nadal obsługują oficjalne launchery.
- Skaner pokazuje kandydatów EXE. Nazwa pliku nie zawsze jest nazwą gry, dlatego użytkownik wybiera plik ręcznie.
- Czas gry jest przybliżony i opiera się na procesie uruchomionym przez aplikację. Gry uruchamiające osobny proces potomny mogą być mierzone niedokładnie.
- Zamknięcie NOVA GAME TOOL kończy naliczanie bieżącej sesji, nawet gdy gra nadal działa.
- Monitoring CPU/RAM jest podstawowy; temperatury GPU/CPU i zaawansowane metryki wymagają osobnych integracji.

## Pliki projektu

- `src/main.py` — aplikacja.
- `requirements.txt` — zależności uruchomieniowe.
- `requirements-build.txt` — zależności do budowania EXE.
- `build_windows.bat` — lokalny build Windows.
- `.github/workflows/build-windows.yml` — automatyczny build CI.

## Plan rozwoju

1. Lepsze integracje z oficjalnymi manifestami bibliotek Steam/Epic/GOG.
2. Okładki, ulubione, kategorie i sortowanie.
3. Dokładniejsze monitorowanie procesów gry i sesji.
4. Profile ustawień, skróty i argumenty uruchamiania.
5. Kopie zapasowe wybranych folderów zapisów gier.
6. Dodatkowe metryki GPU i temperatur z bezpiecznym wykrywaniem sensorów.
7. Instalator Windows, ikona aplikacji i podpisywanie wydania.
