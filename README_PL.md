# NOVA GAME TOOL 1.0 — ULTRA EDITION

Starter aplikacji Windows do zarządzania biblioteką gier.

## Działa w prototypie
- Ciemny interfejs NOVA CYBER.
- Lokalna biblioteka gier zapisywana w `%APPDATA%\\NOVA_GAME_TOOL`.
- Ręczne dodawanie plików EXE.
- Uruchamianie gier bezpośrednio z launchera.
- Filtry biblioteki: Steam, Epic Games, GOG i Lokalna.
- Skanowanie typowych folderów instalacyjnych w poszukiwaniu plików EXE (wybór ręczny).
- Licznik uruchomień, ostatnie uruchomienie i podstawowe naliczanie czasu sesji.
- Kopia zapasowa biblioteki JSON.
- Podstawowy odczyt CPU/RAM przez psutil.

## Ważne ograniczenia
- Aplikacja nie loguje się do Steam/Epic/GOG i nie zastępuje ich oficjalnych klientów.
- Integracja platform w tej wersji polega na katalogowaniu i uruchamianiu lokalnych plików gry.
- Skaner pokazuje kandydatów EXE; użytkownik wybiera właściwy plik.
- Czas gry jest naliczany od uruchomienia z NOVA; zamknięcie aplikacji może przerwać bieżącą sesję.
- Aktualizacje gier nadal obsługują oficjalne launchery platform.

## Wymagania
- Windows 10/11 64-bit
- Python 3.10+
- Połączenie internetowe tylko do instalacji zależności

## Uruchomienie ze źródeł
```bat
py -m venv .venv
.venv\\Scripts\\activate
py -m pip install -r requirements.txt
py src\\main.py
```

## Budowanie EXE
Uruchom `build_windows.bat`. Wynik znajdziesz w `dist\\NOVA GAME TOOL\\`.

## Kolejne etapy
1. Integracje z bibliotekami Steam/Epic/GOG na podstawie ich oficjalnych mechanizmów.
2. Okładki gier, kategorie, ulubione i sortowanie.
3. Dokładniejsze śledzenie czasu procesu.
4. Profile ustawień, skróty i argumenty uruchamiania.
5. Backup wybranych folderów zapisów.
6. Monitoring GPU/temperatur z bezpiecznym wykrywaniem dostępnych sensorów.
7. Instalator Windows, ikona, podpisywanie i testy.
