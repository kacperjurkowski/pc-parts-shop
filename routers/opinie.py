from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from db import get_connection

router = APIRouter(prefix="/opinie", tags=["Opinie"])

# --- modele danych wejściowych ---
class DodajOpinie(BaseModel):
    uzytkownikID: int
    produktID: int
    ocena: int = Field(ge=1, le=5)
    tekst: str | None = Field(default=None, max_length=500)


# --- endpointy ---
@router.get("/produkt/{produktID}", summary="Opinie i średnia ocena produktu")
def opinie_produktu(produktID: int):
    """Zwraca średnią ocenę (do 2 miejsc po przecinku), liczbę opinii oraz listę recenzji dla danego produktu. Zwraca 404, gdy produkt nie istnieje."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    
    kursor.execute("SELECT produktID FROM Produkt WHERE produktID = %s", (produktID,))
    if kursor.fetchone() is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")

    kursor.execute("""
        SELECT ROUND(AVG(ocena), 2) AS srednia_ocena, COUNT(*) AS liczba_opinii
        FROM Opinia
        WHERE produktID = %s
    """, (produktID,))
    podsumowanie = kursor.fetchone()

    kursor.execute("""
        SELECT o.opiniaID, o.uzytkownikID, u.imie, o.ocena, o.tekst, o.created_at
        FROM Opinia o
        JOIN Uzytkownik u ON u.uzytkownikID = o.uzytkownikID
        WHERE o.produktID = %s
        ORDER BY o.created_at DESC
    """, (produktID,))
    opinie = kursor.fetchall()

    kursor.close()
    polaczenie.close()
    return {
        "produktID": produktID,
        "srednia_ocena": podsumowanie["srednia_ocena"],
        "liczba_opinii": podsumowanie["liczba_opinii"],
        "opinie": opinie
    }

@router.post("", summary="Dodaj opinię o produkcie")
def dodaj_opinie(dane: DodajOpinie):
    """Dodaje opinię (1-5) i tekst (max 500 znaków). Zwraca 404, gdy produkt nie istnieje, gdy użytkownik nie istnieje, 403, gdy klient nie kupił produktu i gdy konto jest dezaktywowane, oraz 409, gdy wystawił już opinię."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    # 0. Sprawdzenie, czy użytkownik istnieje i jest aktywny
    kursor.execute("""
        SELECT is_active
        FROM Uzytkownik
        WHERE uzytkownikID = %s
    """,(dane.uzytkownikID,))

    konto = kursor.fetchone()

    if konto is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika")

    if not konto["is_active"]:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=403, detail="Konto jest dezaktywowane")
    
    # 1. Sprawdzenie, czy produkt istnieje
    kursor.execute("SELECT produktID FROM Produkt WHERE produktID = %s", (dane.produktID,))
    if kursor.fetchone() is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")

    # 2. Sprawdzenie, czy klient faktycznie kupił dany produkt
    kursor.execute("""
        SELECT 1
        FROM Zamowienie z
        JOIN PozycjaZamowienia pz ON pz.zamowienieID = z.zamowienieID
        WHERE z.uzytkownikID = %s
          AND pz.produktID = %s
          AND z.status NOT IN ('koszyk', 'anulowane')
        LIMIT 1
    """, (dane.uzytkownikID, dane.produktID))
    if kursor.fetchone() is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=403, detail="Opinię mogą wystawić wyłącznie klienci, którzy zakupili ten produkt")

    # 3. Sprawdzenie, czy użytkownik nie wystawił już opinii dla tego produktu
    kursor.execute("""
        SELECT opiniaID FROM Opinia
        WHERE uzytkownikID = %s AND produktID = %s
    """, (dane.uzytkownikID, dane.produktID))
    if kursor.fetchone() is not None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=409, detail="Użytkownik wystawił już opinię dla tego produktu")

    # 4. Zapis opinii
    kursor.execute("""
        INSERT INTO Opinia (uzytkownikID, produktID, tekst, ocena)
        VALUES (%s, %s, %s, %s)
    """, (dane.uzytkownikID, dane.produktID, dane.tekst, dane.ocena))
    opiniaID = kursor.lastrowid

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"opiniaID": opiniaID, "produktID": dane.produktID, "ocena": dane.ocena}