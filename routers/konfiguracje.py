import secrets
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from db import get_connection

router = APIRouter(prefix="/konfiguracje", tags=["Konfiguracje"])

# --- modele danych wejściowych ---
class PozycjaZestawu(BaseModel):
    produktID: int
    ilosc: int = Field(default=1, gt=0)

class NowaKonfiguracja(BaseModel):
    pozycje: list[PozycjaZestawu] = Field(min_length=1)

# --- endpointy ---

@router.post("/sprawdz-zgodnosc", summary="Sprawdź zgodność wybranych podzespołów")
def sprawdz_zgodnosc(dane: NowaKonfiguracja):
    """Sprawdza zgodność wybranych podzespołów bez zapisywania zestawu: socket procesora i płyty głównej, typ RAM względem płyty i procesora, obsługę dysków M.2 NVMe oraz moc zasilacza (TDP procesora i karty graficznej + 100 W). Zestaw może mieć najwyżej jeden procesor, płytę główną, kartę graficzną i zasilacz. Zwraca wynik zgodny, listę problemów i ostrzeżeń. Zwraca 400, gdy produkt powtarza się w zestawie, i 404, gdy któryś produkt nie istnieje."""

    idki = [pozycja.produktID for pozycja in dane.pozycje]
    if len(idki) != len(set(idki)):
        raise HTTPException(status_code=400, detail="Produkt może wystąpić w zestawie tylko raz")

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        return _ocen_zgodnosc_produktow(kursor, idki)
    finally:
        kursor.close()
        polaczenie.close()

@router.post("/{uzytkownikID}", summary="Zapisz zestaw z konfiguratora")
def generator_tokenu(uzytkownikID: int, dane: NowaKonfiguracja):
    """Zapisuje zestaw podzespołów użytkownika i generuje 8-znakowy token do udostępniania. Zwraca 404, gdy użytkownik lub któryś produkt nie istnieje albo produkt jest wycofany, 403, gdy konto jest dezaktywowane, i 400, gdy produkt powtarza się w zestawie."""

    idki = [pozycja.produktID for pozycja in dane.pozycje]      #lista identyfikatorów produktów z zestawu
    if len(idki) != len(set(idki)):     #set - zbiór w którym każda wartość występuje tylko raz
        raise HTTPException(status_code=400, detail="Produkt może wystąpić w zestawie tylko raz")

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT is_active 
        FROM Uzytkownik 
        WHERE uzytkownikID = %s
    """,(uzytkownikID,))
    
    konto = kursor.fetchone()

    if konto is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika")
    
    if not konto["is_active"]:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=403, detail="Konto jest dezaktywowane")
    
    for pozycja in dane.pozycje:
        kursor.execute("""
            SELECT produktID
            FROM Produkt
            WHERE produktID = %s AND is_active = TRUE
        """,(pozycja.produktID,))

        if kursor.fetchone() is None:
            kursor.close()
            polaczenie.close()
            raise HTTPException(status_code=404, detail=f"Nie znaleziono produktu {pozycja.produktID}")
    
    token = secrets.token_urlsafe(6)            #secrets - losowanie wartości | 6 - ilość losowych bajtów dających 8 znaków | urlsafe - tylko litery, cyfry, -. _  

    kursor.execute("""
        INSERT INTO Konfiguracja (uzytkownikID, token)
        VALUES (%s, %s)
    """,(uzytkownikID, token))

    konfiguracjaID = kursor.lastrowid

    for pozycja in dane.pozycje:
        kursor.execute("""
            INSERT INTO PozycjaKonfiguracji (konfiguracjaID, produktID, ilosc)
            VALUES (%s, %s, %s)
        """,(konfiguracjaID, pozycja.produktID, pozycja.ilosc))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"konfiguracjaID": konfiguracjaID, "token": token}

@router.get("/token/{token}", summary="Podgląd zestawu po tokenie")
def udostepnianie(token: str):  
    """Zwraca zestaw o podanym tokenie: produkty z typem, ilością i aktualną ceną, łączną wartość oraz informację, czy produkt jest nadal w ofercie. Nie wymaga logowania, bo służy do udostępniania. Zwraca 404, gdy zestaw nie istnieje."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT konfiguracjaID
        FROM Konfiguracja
        WHERE token = %s
        COLLATE utf8mb4_bin
    """,(token,))   #COLLATE utf8mb4_bin - rozróżnianie wielkości liter

    konfiguracja = kursor.fetchone()

    if konfiguracja is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono zestawu")

    kursor.execute("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ, pk.ilosc, p.cena, pk.ilosc * p.cena AS wartosc, p.is_active
        FROM PozycjaKonfiguracji pk
        JOIN Produkt p ON p.produktID = pk.produktID
        JOIN Typ t ON t.typID = p.typID
        WHERE pk.konfiguracjaID = %s
    """,(konfiguracja["konfiguracjaID"],))

    pozycje = kursor.fetchall()

    suma = sum(pozycja["wartosc"] for pozycja in pozycje)

    kursor.close()
    polaczenie.close()
    return {"konfiguracjaID": konfiguracja["konfiguracjaID"], "token": token, "pozycje": pozycje, "suma": suma}

@router.post("/{konfiguracjaID}/do-koszyka", summary="Dodaj zestaw do koszyka")
def przenies_do_koszyka(konfiguracjaID: int, uzytkownikID: int, potwierdz: bool = False):
    """Dodaje aktywne produkty z zestawu do koszyka użytkownika. Tworzy koszyk, jeśli go nie ma, i zwiększa ilość produktów, które już w nim są. Produkty wycofane z oferty pomija i zwraca ich nazwy. Zestaw z ostrzeżeniami wymaga potwierdz=true. Zwraca 404, gdy użytkownik lub zestaw nie istnieje i 403, gdy konto jest dezaktywowane. Zwraca 409 z listą problemów, gdy zestaw zawiera błąd zgodności."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT is_active 
        FROM Uzytkownik 
        WHERE uzytkownikID = %s
    """,(uzytkownikID,))
    
    konto = kursor.fetchone()

    if konto is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika")
    
    if not konto["is_active"]:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=403, detail="Konto jest dezaktywowane")

    kursor.execute("""
        SELECT konfiguracjaID
        FROM Konfiguracja
        WHERE konfiguracjaID = %s
    """,(konfiguracjaID,))

    if kursor.fetchone() is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono zestawu")

    kursor.execute("""
        SELECT produktID
        FROM PozycjaKonfiguracji
        WHERE konfiguracjaID = %s
    """,(konfiguracjaID,))

    idki = [w["produktID"] for w in kursor.fetchall()]
    wynik = _ocen_zgodnosc_produktow(kursor, idki)

    if not wynik["zgodny"]:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=409, detail={"komunikat": "Zestaw zawiera błędy zgodności", "problemy": wynik["problemy"]})

    if wynik["ostrzezenia"] and not potwierdz:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=409, detail={"komunikat": "Zestaw ma ostrzeżenia. Aby go dodać, wyślij potwierdz=true", "ostrzezenia": wynik["ostrzezenia"]})

    kursor.execute("""
        SELECT zamowienieID FROM Zamowienie
        WHERE uzytkownikID = %s AND status = 'koszyk'
    """, (uzytkownikID,))

    koszyk = kursor.fetchone()

    if koszyk is None:
        kursor.execute("""
            INSERT INTO Zamowienie (uzytkownikID) VALUES (%s)
        """, (uzytkownikID,))

        zamowienieID = kursor.lastrowid
    else:
        zamowienieID = koszyk["zamowienieID"]

    kursor.execute("""
        INSERT INTO PozycjaZamowienia (zamowienieID, produktID, ilosc)
        SELECT %s, pk.produktID, pk.ilosc
        FROM PozycjaKonfiguracji pk
        JOIN Produkt p ON p.produktID = pk.produktID
        WHERE pk.konfiguracjaID = %s AND p.is_active = TRUE
        ON DUPLICATE KEY UPDATE ilosc = PozycjaZamowienia.ilosc + pk.ilosc
    """,(zamowienieID, konfiguracjaID)) #Produkt już leżacy w koszyku dostaje dodaną ilość z zestawu  

    kursor.execute("""
        SELECT p.nazwa
        FROM PozycjaKonfiguracji pk
        JOIN Produkt p ON p.produktID = pk.produktID
        WHERE pk.konfiguracjaID = %s AND p.is_active = FALSE
    """,(konfiguracjaID,))

    pominiete = [w["nazwa"] for w in kursor.fetchall()] #skrócony zapis pętli, zwraca listę produktów pominiętych przy dodawaniu do koszyka

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"zamowienieID": zamowienieID, "pominiete": pominiete}

def _ocen_zgodnosc_produktow(kursor, produkt_ids: list[int]):
    """Sprawdza zgodność podzespołów na podstawie tabel specyfikacji oraz szacuje zapotrzebowanie na moc."""

    format_placeholders = ", ".join(["%s"] * len(produkt_ids))

    kursor.execute(f"""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
        WHERE p.produktID IN ({format_placeholders})
    """, produkt_ids)
    produkty = kursor.fetchall()

    if len(produkty) != len(set(produkt_ids)):
        raise HTTPException(status_code=404, detail="Jeden lub więcej produktów nie istnieje")

    kursor.execute(f"SELECT * FROM SpecyfikacjaProcesor WHERE produktID IN ({format_placeholders})", produkt_ids)
    procesory = kursor.fetchall()
    cpu = procesory[0] if procesory else None

    kursor.execute(f"SELECT * FROM SpecyfikacjaPlyty WHERE produktID IN ({format_placeholders})", produkt_ids)
    plyty = kursor.fetchall()
    plyta = plyty[0] if plyty else None

    kursor.execute(f"SELECT * FROM SpecyfikacjaRAM WHERE produktID IN ({format_placeholders})", produkt_ids)
    ramy = kursor.fetchall()

    kursor.execute(f"SELECT * FROM SpecyfikacjaKartyGraficznej WHERE produktID IN ({format_placeholders})", produkt_ids)
    karty = kursor.fetchall()
    gpu = karty[0] if karty else None

    kursor.execute(f"SELECT * FROM SpecyfikacjaZasilacza WHERE produktID IN ({format_placeholders})", produkt_ids)
    zasilacze = kursor.fetchall()
    zasilacz = zasilacze[0] if zasilacze else None

    kursor.execute(f"SELECT * FROM SpecyfikacjaDysku WHERE produktID IN ({format_placeholders})", produkt_ids)
    dyski = kursor.fetchall()

    problemy = []
    ostrzezenia = []

    if len(procesory) > 1:
        problemy.append("Zestaw może zawierać tylko jeden procesor")
    if len(plyty) > 1:
        problemy.append("Zestaw może zawierać tylko jedną płytę główną")
    if len(karty) > 1:
        problemy.append("Zestaw może zawierać tylko jedną kartę graficzną")
    if len(zasilacze) > 1:
        problemy.append("Zestaw może zawierać tylko jeden zasilacz")

    if cpu and plyta and cpu["socket"] != plyta["socket"]:
        problemy.append(f"Niezgodny socket: procesor wymaga {cpu['socket']}, a płyta główna posiada {plyta['socket']}")

    for ram in ramy:
        if plyta and ram["typRAM"] != plyta["typRAM"]:
            problemy.append(f"Niezgodny typ pamięci RAM: moduł {ram['typRAM']}, a płyta główna obsługuje {plyta['typRAM']}")
        if cpu and ram["typRAM"] != cpu["typRAM"]:
            problemy.append(f"Niezgodny typ pamięci RAM: moduł {ram['typRAM']}, a procesor obsługuje {cpu['typRAM']}")

    for dysk in dyski:
        if plyta and dysk["typInterfejsuDysku"] == "M.2 NVMe" and plyta["typInterfejsuDysku"] != "M.2 NVMe":
            problemy.append("Płyta główna nie obsługuje dysków M.2 NVMe")

    tdp_cpu = cpu["tdp"] if cpu else 0
    tdp_gpu = gpu["tdp"] if gpu else 0
    szacowane_zuzycie = tdp_cpu + tdp_gpu + (100 if (cpu or gpu) else 0)

    if zasilacz and szacowane_zuzycie > 0:
        if zasilacz["moc"] < szacowane_zuzycie:
            problemy.append(f"Za słaby zasilacz ({zasilacz['moc']} W): zalecana moc zestawu to minimum {szacowane_zuzycie} W")
        elif zasilacz["moc"] < szacowane_zuzycie + 100:
            ostrzezenia.append(f"Niewielki zapas mocy zasilacza ({zasilacz['moc']} W przy zalecanych {szacowane_zuzycie} W)")

    return {
        "zgodny": len(problemy) == 0,
        "problemy": problemy,
        "ostrzezenia": ostrzezenia,
        "szacowane_zuzycie_mocy_W": szacowane_zuzycie,
        "moc_zasilacza_W": zasilacz["moc"] if zasilacz else None,
    }


@router.get("/token/{token}/zgodnosc", summary="Sprawdź zgodność zapisanego zestawu po tokenie")
def sprawdz_zgodnosc_po_tokenie(token: str):
    """Sprawdza zgodność zapisanego zestawu o podanym tokenie według tych samych reguł co POST /konfiguracje/sprawdz-zgodnosc. Nie wymaga logowania. Token rozróżnia wielkość liter. Zwraca 404, gdy zestaw nie istnieje."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        kursor.execute("""
            SELECT konfiguracjaID
            FROM Konfiguracja
            WHERE token = %s COLLATE utf8mb4_bin
        """, (token,))
        konfiguracja = kursor.fetchone()
        if konfiguracja is None:
            raise HTTPException(status_code=404, detail="Nie znaleziono zestawu")

        kursor.execute("""
            SELECT produktID FROM PozycjaKonfiguracji
            WHERE konfiguracjaID = %s
        """, (konfiguracja["konfiguracjaID"],))
        idki = [w["produktID"] for w in kursor.fetchall()]

        wynik = _ocen_zgodnosc_produktow(kursor, idki)
        wynik["token"] = token
        return wynik
    finally:
        kursor.close()
        polaczenie.close()

        