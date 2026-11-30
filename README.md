# pc-parts-shop
Sklep internetowy z podzespołami komputerowymi i konfiguratorem zgodności. Projekt zaliczeniowy z przedmiotu Bazy Danych.

## 1. Instalacja MySQL (Windows)

1. Pobierz [**MySQL Installer**](https://dev.mysql.com/downloads/installer/)
   - wybierz **mysql-installer-community-8.0.46.0.msi**
2. Uruchom instalator i wybierz typ instalacji **Custom**, a następnie zaznacz:
   - `MySQL Servers → MySQL Server → MySQL Server 8.0 → MySQL Server 8.0.46 – X64`,
   - `Applications → MySQL Workbench → MySQL Workbench 8.0 → wersja X64`.
3. Kliknij `Execute`, aby zainstalować wybrane produkty, a następnie przejdź do konfiguracji serwera.
4. W konfiguracji serwera:
   - `Config Type:` Development Computer, port 3306,
   - `Authentication Method:` pozostaw zalecaną opcję (Use Strong Password Encryption),
   - `Accounts and Roles:` ustaw własne hasło (wpiszesz je później w pliku **.env**),
   - zaznacz opcję uruchamiania MySQL jako **usługi Windows** przy starcie systemu.
5. Sprawdź, czy serwer działa: uruchom MySQL Workbench i połącz się z `localhost:3306` jako `root`, aby sprawdzić, czy serwer działa.

## 2. Utworzenie bazy sklep_pc

### Kolejność uruchamiania plików bazy sklep_pc

Pliki znajdują się w folderze `database/`. Uruchom je w MySQL Workbench w tej kolejności:

| Krok | Plik | Co tworzy |
|---|---|---|
| 1 | `schema.sql` | bazę `sklep_pc` i wszystkie tabele |
| 2 | `views_procedures.sql` | widok `v_wartosc_zamowien` i procedurę `zmien_status_zamowienia` |
| 3 | `seed.sql` | dane testowe |

Kolejność ma znaczenie: widok, procedura i dane testowe odwołują się do tabel, więc `schema.sql` musi być pierwszy.

### Reset bazy do stanu początkowego

Przed ponownym testowaniem usuń bazę i uruchom pliki od nowa:

```bash
DROP DATABASE sklep_pc;
```

Następnie wykonaj kroki 1–3. Samo ponowne uruchomienie `schema.sql` nie wystarczy, bo tabele już istnieją.

## 3. Uruchomienie backendu

### Instalacja bibliotek Pythona

W głównym folderze projektu wykonaj:

```bash
python -m pip install -r requirements.txt
```

### Konfiguracja połączenia z bazą

Skopiuj plik **.env.example** jako **.env** i uzupełnij dane dostępowe:

```
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=twoje_haslo
DB_NAME=sklep_pc
```

Plik **.env** jest wykluczony z repozytorium (`.gitignore`) i nie powinien być publikowany.

### Start serwera

W głównym folderze projektu wykonaj:

```bash
uvicorn main:app --reload
```

Po uruchomieniu serwer jest dostępny pod adresem **http://127.0.0.1:8000**. Flaga `--reload` automatycznie przeładowuje serwer po zapisaniu zmian w kodzie.

## 4. Dokumentacja API

FastAPI automatycznie generuje dokumentację wszystkich endpointów:

- **Swagger UI:** http://127.0.0.1:8000/docs – lista endpointów z możliwością ich testowania (przycisk „Try it out”).
- **ReDoc:** http://127.0.0.1:8000/redoc – ta sama dokumentacja w formie do czytania.

Dokumentacja jest dostępna tylko wtedy, gdy serwer jest uruchomiony.
