# pc-parts-shop
Sklep internetowy z podzespołami komputerowymi i konfiguratorem zgodności. Projekt zaliczeniowy z przedmiotu Bazy Danych.

## Struktura projektu

```
pc-parts-shop/
├── database/
│   ├── schema.sql
│   ├── views_procedures.sql
│   ├── seed.sql
│   └── skrypt_do_szyfrowania_hasel.py         – generator skrótów haseł do seed.sql
├── docs/
│   └── openapi.json                           – dokumentacja API w standardzie OpenAPI
├── routers/
│   ├── __init__.py                            – oznacza folder jako pakiet Pythona
│   ├── produkty.py
│   ├── koszyk.py
│   ├── zamowienia.py
│   ├── raporty.py
│   ├── admin.py
│   ├── auth.py
│   ├── konfiguracje.py
│   ├── specyfikacje.py
│   └── opinie.py
├── main.py
├── db.py
├── test_connection.py
├── requirements.txt
├── .env.example                               – wzór konfiguracji (skopiuj jako .env)
└── README.md
```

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
5. Uruchom MySQL Workbench i połącz się z `localhost:3306` jako `root`, aby sprawdzić, czy serwer działa.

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

```sql
DROP DATABASE sklep_pc;
```

Następnie wykonaj kroki 1–3. Samo ponowne uruchomienie `schema.sql` nie wystarczy, bo tabele już istnieją.

### Konta testowe

Poniżej fragment danych testowych z tabeli `Uzytkownik`, które pozwalają przetestować logowanie i role. 

Wszystkie konta mają hasło `Haslo1234`. Skróty haseł w `seed.sql` wygenerowano skryptem `database/skrypt_do_szyfrowania_hasel.py` (bcrypt). Przy dodawaniu nowych kont testowych uruchom go ponownie z odpowiednią liczbą w `range(...)`.

| uzytkownikID | rola | imie | nazwisko | email | is_active |
|---|---|---|---|---|---|
| 1 | klient | Bartosz | Starkowski | bartosz.starkowski@example.com | TRUE |
| 2 | klient | Patryk | Małecki | mallecckii@example.com | TRUE |
| 3 | klient | Tomasz | Chmurowski | tomeczek.chmurka@example.com | TRUE |
| 4 | administrator | Kacper | Jurkowski | kacper.jurkowski122@example.com | TRUE |
| 5 | administrator | Mateusz | Woźniak | mati_wozniak67@example.com | TRUE |
| 6 | klient | Wiktor | Marcinek | raptoressa@example.com | TRUE |
| 7 | klient | Patryk | Talerz | liczbapido@example.com | FALSE |
| 8 | klient | Kuba | Cebula | superautomamy@example.com | TRUE |
| 9 | klient | Igor | Romanowski | igorrecky@example.com | TRUE |
| 10 | klient | Hubert | Eldorado | huber.eldorado7@example.com | FALSE |

Pominięto kolumny `haslo_hash`, `telefon` i `created_at`, bo nie są potrzebne do logowania. Pełne dane znajdują się w `seed.sql`.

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
- **Plik OpenAPI:** `docs/openapi.json` – opis wszystkich endpointów w standardzie OpenAPI, wygenerowany przez FastAPI. Można go otworzyć bez uruchamiania serwera, np. w editor.swagger.io.

Dokumentacja jest dostępna tylko wtedy, gdy serwer jest uruchomiony.

## 5. Konwencje API

### Kody odpowiedzi

| Kod | Znaczenie | Przykład |
|---|---|---|
| 200 | operacja udana | lista produktów, złożone zamówienie |
| 400 | błędne dane w żądaniu | `cena_min` większa niż `cena_max`, pusty koszyk, hasło dłuższe niż 72 bajty |
| 401 | nieudane logowanie lub nieznany użytkownik w panelu administratora | błędne hasło |
| 403 | brak uprawnień lub konto dezaktywowane | klient w panelu administratora, opinia bez zakupu |
| 404 | zasób nie istnieje | nieznany produkt, zestaw lub zamówienie |
| 409 | konflikt ze stanem danych | zajęty e-mail, brak towaru, niezgodny zestaw, niedozwolona zmiana statusu |
| 422 | walidacja typów i zakresów (Pydantic) | `strona=0`, ocena spoza 1–5, ujemna cena |

### Stronicowanie

`GET /produkty` zwraca wyniki po 20 na stronę. Numer strony podaje się parametrem `strona` (od 1), np. `/produkty?strona=2`.

### Statusy zamówienia

```
koszyk ──(złożenie)──→ nowe ──→ opłacone ──→ wysłane ──→ dostarczone
                         │          │
                         └──────────┴──→ anulowane
```

- Status zmienia się tylko do przodu, przeskoki są dozwolone (np. `nowe → wysłane`).
- Anulować można tylko zamówienie przed wysyłką. Anulowanie zwraca sztuki na stan magazynowy.
- `dostarczone` i `anulowane` są statusami końcowymi.

## 6. Uproszczenia przyjęte w projekcie

- **Identyfikacja użytkownika:** endpointy przyjmują `uzytkownikID` w adresie (np. `/koszyk/1`) lub w parametrze (np. `?uzytkownikID=4` w panelu administratora). Logowanie sprawdza hasło i zwraca ID oraz rolę, ale kolejne żądania nie są zabezpieczone tokenem.
- **Wylogowanie:** backend nie przechowuje sesji, więc wylogowanie polega na usunięciu `uzytkownikID` po stronie frontendu. Osobny endpoint nie jest potrzebny.
- **HTTP zamiast HTTPS:** aplikacja działa lokalnie. Przy wdrożeniu na serwer wymagany jest HTTPS, bo hasła przy logowaniu są przesyłane w treści żądania.
- **CORS:** backend dopuszcza żądania z frontendu pod adresem `http://localhost:5173` (domyślny port Vite).
- **Zestawy (WF.40):** nie zrealizowano listy, edycji i usuwania zapisanych zestawów (priorytet „Could”). Zapisany zestaw można obejrzeć po tokenie i dodać do koszyka.
- **Powiadomienia i kody rabatowe (WB.10, WB.11):** poza zakresem, bo wymagają nowych tabel.
- **Zmiana typu produktu:** `PUT /admin/produkty/{id}` pozwala zmienić `typID` produktu, który ma już specyfikację. Stara specyfikacja zostaje wtedy w tabeli poprzedniego typu i trzeba ją poprawić ręcznie.
