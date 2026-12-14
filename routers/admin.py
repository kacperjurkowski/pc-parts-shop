from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field  
from decimal import Decimal
from mysql.connector import IntegrityError
from db import get_connection

router = APIRouter(prefix="/admin", tags=["Administrator"])

# --- modele danych wejściowych ---
class ZmienStan(BaseModel):
    dostepnosc: int = Field(ge=0)

class NowyProdukt(BaseModel):
    nazwa: str = Field(min_length=1, max_length=150)
    typID: int
    cena: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    dostepnosc: int = Field(default=0, ge=0)

class EdytujProdukt(BaseModel):
    nazwa: str = Field(min_length=1, max_length=150)
    typID: int
    cena: Decimal = Field(gt=0, max_digits=10, decimal_places=2)

def sprawdz_administratora(uzytkownikID: int):
    """Zgłasza 401, gdy użytkownik nie istnieje lub jest nieaktywny, i 403, gdy nie jest administratorem."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT rola, is_active
        FROM Uzytkownik
        WHERE uzytkownikID = %s
    """,(uzytkownikID,))

    uzytkownik = kursor.fetchone()

    kursor.close()
    polaczenie.close()

    if uzytkownik is None or not uzytkownik["is_active"]:
        raise HTTPException(status_code=401, detail="Nieznany lub nieaktywny użytkownik")

    if uzytkownik["rola"] != "administrator":
        raise HTTPException(status_code=403, detail="Brak uprawnień administratora")

# --- endpointy ---
@router.get("/produkty/niski-stan", summary="Produkty z niskim stanem magazynowym")
def niski_stan(uzytkownikID: int, prog: int = Query(default=5, ge=0)):
    """Zwraca aktywne produkty, których dostępność jest mniejsza niż prog (domyślnie 5), od najmniejszego stanu. Wycofane produkty są pomijane. Gdy wszystkich produktów jest dość, zwraca pustą listę. Zwraca 422, gdy prog jest ujemny. Wymaga roli administratora, zwraca 403 dla klienta i 401 dla nieznanego użytkownika."""

    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ, p.dostepnosc
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
        WHERE p.is_active = TRUE AND p.dostepnosc < %s
        ORDER BY p.dostepnosc, p.nazwa
    """,(prog,))

    lista = kursor.fetchall()

    kursor.close()
    polaczenie.close()
    return lista

@router.put("/produkty/{produktID}/wycofaj", summary="Wycofaj produkt z oferty")
def wycofanie_produktu(produktID: int, uzytkownikID: int):
    """Ustawia is_active = FALSE: produkt znika z katalogu i nie można go dodać do koszyka, ale zostaje w historii zamówień. Zwraca 404, gdy produkt nie istnieje, i 409, gdy jest już wycofany. Wymaga roli administratora, zwraca 403 dla klienta i 401 dla nieznanego użytkownika."""

    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT is_active
        FROM Produkt 
        WHERE produktID = %s
    """,(produktID,))

    produkt = kursor.fetchone()

    if produkt is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")

    if not produkt["is_active"]: 
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=409, detail="Produkt jest już wycofany")

    kursor.execute("""
            UPDATE Produkt
            SET is_active = FALSE
            WHERE produktID = %s
        """,(produktID,))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"produktID": produktID, "wycofany": True}

@router.put("/produkty/{produktID}/stan", summary="Zmień stan magazynowy produktu")
def zmien_stan(produktID: int, uzytkownikID: int, dane: ZmienStan):
    """Ustawia nową liczbę sztuk produktu na magazynie poprzez nadpisanie. Działa także dla produktów wycofanych. Zwraca 404, gdy produkt nie istnieje. Wymaga roli administratora. Zwraca 403 dla klienta, 401 dla nieznanego użytkownika."""

    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT produktID
        FROM Produkt
        WHERE produktID = %s
    """,(produktID,))

    produkt = kursor.fetchone()

    if produkt is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")

    kursor.execute("""
        UPDATE Produkt
        SET dostepnosc = %s
        WHERE produktID = %s
    """,(dane.dostepnosc, produktID))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()

    return {"produktID": produktID, "dostepnosc": dane.dostepnosc}

@router.post("/produkty", summary="Dodaj produkt")
def dodawanie_produktu(uzytkownikID: int, dane: NowyProdukt):
    """Dodaje nowy aktywny produkt do katalogu. Zwraca 400, gdy typID nie istnieje w słowniku typów. Wymaga roli administratora. Zwraca 403 dla klienta, 401 dla nieznanego użytkownika."""

    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    try:
        kursor.execute("""
            INSERT INTO Produkt (nazwa, typID, cena, dostepnosc)
            VALUES (%s, %s, %s, %s)
        """,(dane.nazwa, dane.typID, dane.cena, dane.dostepnosc))

        polaczenie.commit()

    except IntegrityError:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=400, detail="Nie istnieje typ o podanym typID")

    produktID = kursor.lastrowid

    kursor.close()
    polaczenie.close()
    return {"produktID": produktID, "nazwa": dane.nazwa, "typID": dane.typID, "cena": dane.cena, "dostepnosc": dane.dostepnosc}

@router.put("/produkty/{produktID}", summary="Edytuj produkt")
def edytuj_produkt(uzytkownikID: int, produktID: int, dane: EdytujProdukt):
    """Zmienia nazwę, typ i cenę produktu. Nowa cena nie wpływa na złożone zamówienia, które mają zapisaną cenę z chwili zakupu. Zwraca 404, gdy produkt nie istnieje, i 400, gdy typID nie istnieje. Wymaga roli administratora. Zwraca 403 dla klienta, 401 dla nieznanego użytkownika."""
    
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT produktID
        FROM Produkt
        WHERE produktID = %s
    """,(produktID,))

    produkt = kursor.fetchone()

    if produkt is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")

    try:
        kursor.execute("""
            UPDATE Produkt
            SET nazwa = %s, typID = %s, cena = %s
            WHERE produktID = %s
        """,(dane.nazwa, dane.typID, dane.cena, produktID))

        polaczenie.commit()

    except IntegrityError:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=400, detail="Nie istnieje typ o podanym typID")

    kursor.close()
    polaczenie.close()
    return {"produktID": produktID, "nazwa": dane.nazwa, "typID": dane.typID, "cena": dane.cena}