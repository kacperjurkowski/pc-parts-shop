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
@router.post("/{uzytkownikID}", summary="Generowanie tokenu zestawu podzespołów z konfiguratora")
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

    konifguracjaID = kursor.lastrowid

    for pozycja in dane.pozycje:
        kursor.execute("""
            INSERT INTO PozycjaKonfiguracji (konfiguracjaID, produktID, ilosc)
            VALUES (%s, %s, %s)
        """,(konifguracjaID, pozycja.produktID, pozycja.ilosc))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"konfiguracjaID": konifguracjaID, "token": token}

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
def przenies_do_koszyka(konfiguracjaID: int, uzytkownikID: int):
    """Dodaje aktywne produkty z zestawu do koszyka użytkownika. Tworzy koszyk, jeśli go nie ma lub zwiększa ilość produktów, które już w nim są. Produkty wycofane z oferty pomija i zwraca ich nazwy. Zwraca 404, gdy użytkownik lub zestaw nie istnieje i 403, gdy konto jest dezaktywowane."""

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

    if kursor.fetchone() is None:                                                             # [3]
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono zestawu")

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
    

        