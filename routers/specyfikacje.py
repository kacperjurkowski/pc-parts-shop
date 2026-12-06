from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from routers.admin import sprawdz_administratora
from db import get_connection

router = APIRouter(prefix="/specyfikacje", tags=["Specyfikacje"])

# --- modele danych wejściowych ---
class SpecProcesor(BaseModel):
    socket: str = Field(min_length=1, max_length=50)
    liczbaRdzeni: int = Field(gt=0)
    typRAM: str = Field(min_length=1, max_length=20)
    tdp: int = Field(gt=0)

class SpecPlyta(BaseModel):
    socket: str = Field(min_length=1, max_length=50)
    typRAM: str = Field(min_length=1, max_length=20)
    format: str = Field(min_length=1, max_length=20)
    typInterfejsuDysku: str = Field(min_length=1, max_length=50)

class SpecKartaGraficzna(BaseModel):
    pamiecVRAM: int = Field(gt=0)
    ukladGraficzny: str = Field(min_length=1, max_length=100)
    tdp: int = Field(gt=0)

class SpecZasilacz(BaseModel):
    moc: int = Field(gt=0)
    certyfikat: str | None = Field(default=None, max_length=50)

class SpecRAM(BaseModel):
    typRAM: str = Field(min_length=1, max_length=20)
    pojemnosc: int = Field(gt=0)
    taktowanie: int = Field(gt=0)

class SpecDysk(BaseModel):
    typInterfejsuDysku: str = Field(min_length=1, max_length=50)
    pojemnosc: int = Field(gt=0)
    predkoscOdczytu: int = Field(gt=0)


# --- pomocnicza walidacja produktu i typu ---
def _sprawdz_produkt_i_typ(kursor, produktID: int, oczekiwany_typ: str):
    kursor.execute("""
        SELECT p.produktID, t.rodzaj
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
        WHERE p.produktID = %s
    """, (produktID,))
    produkt = kursor.fetchone()
    if produkt is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")
    if produkt["rodzaj"] != oczekiwany_typ:
        raise HTTPException(status_code=400, detail=f"Produkt ma typ '{produkt['rodzaj']}', a oczekiwano '{oczekiwany_typ}'")


# --- endpoint odczytu ---
@router.get("/{produktID}", summary="Pobierz specyfikację techniczną produktu")
def pobierz_specyfikacje(produktID: int):
    """Zwraca dane techniczne produktu z odpowiedniej tabeli specyfikacji w zależności od jego typu. Zwraca 404, gdy produkt lub specyfikacja nie istnieje."""

    tabele = {
        "Procesor":        "SpecyfikacjaProcesor",
        "Płyta główna":    "SpecyfikacjaPlyty",
        "RAM":             "SpecyfikacjaRAM",
        "Karta graficzna": "SpecyfikacjaKartyGraficznej",
        "Zasilacz":        "SpecyfikacjaZasilacza",
        "Dysk":            "SpecyfikacjaDysku",
    }

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
        WHERE p.produktID = %s
    """, (produktID,))
    produkt = kursor.fetchone()

    if produkt is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")

    tabela = tabele.get(produkt["typ"])
    if tabela is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Brak tabeli specyfikacji dla tego typu")

    kursor.execute(f"SELECT * FROM {tabela} WHERE produktID = %s", (produktID,))
    spec = kursor.fetchone()

    kursor.close()
    polaczenie.close()

    if spec is None:
        raise HTTPException(status_code=404, detail="Produkt nie ma jeszcze uzupełnionej specyfikacji")

    return {"produktID": produkt["produktID"], "nazwa": produkt["nazwa"], "typ": produkt["typ"], "specyfikacja": spec}


# --- endpointy administratora (dodawanie / edycja specyfikacji) ---
@router.put("/{produktID}/procesor", summary="Zapisz specyfikację procesora")
def zapisz_spec_procesora(produktID: int, uzytkownikID: int, dane: SpecProcesor):
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        _sprawdz_produkt_i_typ(kursor, produktID, "Procesor")
        kursor.execute("""
            INSERT INTO SpecyfikacjaProcesor (produktID, socket, liczbaRdzeni, typRAM, tdp)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                socket = VALUES(socket), liczbaRdzeni = VALUES(liczbaRdzeni),
                typRAM = VALUES(typRAM), tdp = VALUES(tdp)
        """, (produktID, dane.socket, dane.liczbaRdzeni, dane.typRAM, dane.tdp))
        polaczenie.commit()
    finally:
        kursor.close()
        polaczenie.close()
    return {"produktID": produktID, "zapisano": True}


@router.put("/{produktID}/plyta", summary="Zapisz specyfikację płyty głównej")
def zapisz_spec_plyty(produktID: int, uzytkownikID: int, dane: SpecPlyta):
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        _sprawdz_produkt_i_typ(kursor, produktID, "Płyta główna")
        kursor.execute("""
            INSERT INTO SpecyfikacjaPlyty (produktID, socket, typRAM, format, typInterfejsuDysku)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                socket = VALUES(socket), typRAM = VALUES(typRAM),
                format = VALUES(format), typInterfejsuDysku = VALUES(typInterfejsuDysku)
        """, (produktID, dane.socket, dane.typRAM, dane.format, dane.typInterfejsuDysku))
        polaczenie.commit()
    finally:
        kursor.close()
        polaczenie.close()
    return {"produktID": produktID, "zapisano": True}


@router.put("/{produktID}/karta-graficzna", summary="Zapisz specyfikację karty graficznej")
def zapisz_spec_karty(produktID: int, uzytkownikID: int, dane: SpecKartaGraficzna):
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        _sprawdz_produkt_i_typ(kursor, produktID, "Karta graficzna")
        kursor.execute("""
            INSERT INTO SpecyfikacjaKartyGraficznej (produktID, pamiecVRAM, ukladGraficzny, tdp)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                pamiecVRAM = VALUES(pamiecVRAM), ukladGraficzny = VALUES(ukladGraficzny), tdp = VALUES(tdp)
        """, (produktID, dane.pamiecVRAM, dane.ukladGraficzny, dane.tdp))
        polaczenie.commit()
    finally:
        kursor.close()
        polaczenie.close()
    return {"produktID": produktID, "zapisano": True}


@router.put("/{produktID}/zasilacz", summary="Zapisz specyfikację zasilacza")
def zapisz_spec_zasilacza(produktID: int, uzytkownikID: int, dane: SpecZasilacz):
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        _sprawdz_produkt_i_typ(kursor, produktID, "Zasilacz")
        kursor.execute("""
            INSERT INTO SpecyfikacjaZasilacza (produktID, moc, certyfikat)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE moc = VALUES(moc), certyfikat = VALUES(certyfikat)
        """, (produktID, dane.moc, dane.certyfikat))
        polaczenie.commit()
    finally:
        kursor.close()
        polaczenie.close()
    return {"produktID": produktID, "zapisano": True}


@router.put("/{produktID}/ram", summary="Zapisz specyfikację pamięci RAM")
def zapisz_spec_ram(produktID: int, uzytkownikID: int, dane: SpecRAM):
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        _sprawdz_produkt_i_typ(kursor, produktID, "RAM")
        kursor.execute("""
            INSERT INTO SpecyfikacjaRAM (produktID, typRAM, pojemnosc, taktowanie)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                typRAM = VALUES(typRAM), pojemnosc = VALUES(pojemnosc), taktowanie = VALUES(taktowanie)
        """, (produktID, dane.typRAM, dane.pojemnosc, dane.taktowanie))
        polaczenie.commit()
    finally:
        kursor.close()
        polaczenie.close()
    return {"produktID": produktID, "zapisano": True}


@router.put("/{produktID}/dysk", summary="Zapisz specyfikację dysku")
def zapisz_spec_dysku(produktID: int, uzytkownikID: int, dane: SpecDysk):
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    try:
        _sprawdz_produkt_i_typ(kursor, produktID, "Dysk")
        kursor.execute("""
            INSERT INTO SpecyfikacjaDysku (produktID, typInterfejsuDysku, pojemnosc, predkoscOdczytu)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                typInterfejsuDysku = VALUES(typInterfejsuDysku),
                pojemnosc = VALUES(pojemnosc),
                predkoscOdczytu = VALUES(predkoscOdczytu)
        """, (produktID, dane.typInterfejsuDysku, dane.pojemnosc, dane.predkoscOdczytu))
        polaczenie.commit()
    finally:
        kursor.close()
        polaczenie.close()
    return {"produktID": produktID, "zapisano": True}