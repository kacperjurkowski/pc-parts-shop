from fastapi import APIRouter, HTTPException
from typing import Literal    
from pydantic import BaseModel       
from routers.admin import sprawdz_administratora           
from db import get_connection

router = APIRouter(prefix="/zamowienia", tags=["Zamówienia"])      

# --- modele danych wejściowych ---
class ZmienStatus(BaseModel):
    status: Literal["nowe", "opłacone", "wysłane", "dostarczone", "anulowane"]      #Literal dopuszcza tylko wymienione wartości

KOLEJNOSC_STATUSOW = ["nowe", "opłacone", "wysłane", "dostarczone"]

# --- endpointy ---
@router.post("/{uzytkownikID}", summary="Złóż zamówienie z koszyka")
def skladanie_zamowienia(uzytkownikID: int):
    """Zamienia koszyk użytkownika w zamówienie: zmniejsza stany magazynowe, zapisuje ceny z chwili zakupu i ustawia status 'nowe' z datą złożenia. Zwraca 400, gdy koszyk jest pusty, i 409 z nazwą produktu, gdy produkt został wycofany z oferty lub brakuje towaru. Zwraca 404, gdy użytkownik nie istnieje, i 403, gdy konto jest dezaktywowane."""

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
    SELECT z.zamowienieID, pz.produktID, pz.ilosc, p.nazwa, p.is_active
    FROM Zamowienie z
    JOIN PozycjaZamowienia pz ON pz.zamowienieID = z.zamowienieID
    JOIN Produkt p ON p.produktID = pz.produktID
    WHERE z.uzytkownikID = %s AND z.status = 'koszyk'
    """,(uzytkownikID,))
    pozycje = kursor.fetchall()

    if not pozycje:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=400, detail="Koszyk jest pusty")

    zamowienieID = pozycje[0]["zamowienieID"]

    for pozycja in pozycje:
        if not pozycja["is_active"]:
            kursor.close()
            polaczenie.close()
            raise HTTPException(status_code=409, detail=f"Produkt wycofany z oferty: {pozycja['nazwa']}")
    
    for pozycja in pozycje:
        kursor.execute("""
            UPDATE Produkt
            SET dostepnosc = dostepnosc - %s
            WHERE produktID = %s AND dostepnosc >= %s
        """,(pozycja["ilosc"], pozycja["produktID"], pozycja["ilosc"]))
        
        if kursor.rowcount == 0:
            polaczenie.rollback()
            kursor.close()
            polaczenie.close()
            raise HTTPException(status_code=409, detail=f"Brak towaru: {pozycja['nazwa']}")

    kursor.execute("""
        UPDATE PozycjaZamowienia pz
        JOIN Produkt p ON p.produktID = pz.produktID
        SET pz.cena = p.cena
        WHERE pz.zamowienieID = %s
    """,(zamowienieID,))

    kursor.execute("""
        UPDATE Zamowienie
        SET status = 'nowe', data_zlozenia = NOW()
        WHERE zamowienieID = %s
    """,(zamowienieID,))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"zamowienieID": zamowienieID, "status": "nowe"}

@router.get("/{uzytkownikID}", summary="Lista zamówień klienta")
def lista_zamowien(uzytkownikID: int):
    """Zwraca złożone zamówienia użytkownika z datą złożenia, statusem i łączną wartością z widoku v_wartosc_zamowien oraz datą ostatniej zmiany statusu, od najnowszego. Gdy użytkownik nie ma zamówień, zwraca pustą listę."""
    
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT v.*, z.updated_at AS ostatnia_zmiana_statusu
        FROM v_wartosc_zamowien v
        JOIN Zamowienie z ON z.zamowienieID = v.zamowienieID
        WHERE v.uzytkownikID = %s
        ORDER BY v.data_zlozenia DESC
    """,(uzytkownikID,))

    lista = kursor.fetchall()

    kursor.close()
    polaczenie.close()
    return lista

@router.get("/{uzytkownikID}/{zamowienieID}", summary="Szczegóły zamówienia")
def szczegoly_zamowienia(uzytkownikID: int, zamowienieID: int):
    """Zwraca pozycje zamówienia z ilością i ceną z chwili zakupu. Zwraca 404, gdy zamówienie nie istnieje, należy do innego użytkownika albo jest koszykiem."""
    
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT p.nazwa, pz.ilosc, pz.cena, pz.ilosc * pz.cena AS wartosc
        FROM PozycjaZamowienia pz
        JOIN Zamowienie z ON z.zamowienieID = pz.zamowienieID
        JOIN Produkt p ON p.produktID = pz.produktID
        WHERE z.zamowienieID = %s AND z.uzytkownikID = %s AND z.status <> 'koszyk'
    """,(zamowienieID, uzytkownikID))

    pozycje  = kursor.fetchall()

    if not pozycje:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono zamówienia")
    
    kursor.close()
    polaczenie.close()
    return pozycje 

@router.put("/{zamowienieID}/status", summary="Zmień status zamówienia")
def zmiana_statusu(zamowienieID: int, uzytkownikID: int, dane: ZmienStatus):
    """Zmienia status złożonego zamówienia przez procedurę zmien_status_zamowienia. Status może zmieniać się tylko do przodu (nowe -> opłacone -> wysłane -> dostarczone), a anulować można tylko zamówienie przed wysyłką. Przy anulowaniu zwraca zamówione sztuki na stan magazynowy. Zwraca 404, gdy zamówienie nie istnieje lub jest koszykiem. Zwraca 409, gdy zamówienie jest już dostarczone albo anulowane, przy próbie cofnięcia statusu, ustawienia tego samego statusu albo anulowania wysłanego zamówienia. Wymaga roli administratora, zwraca 403 dla klienta i 401 dla nieznanego użytkownika."""
    
    sprawdz_administratora(uzytkownikID)
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT status 
        FROM Zamowienie 
        WHERE zamowienieID = %s 
    """,(zamowienieID,))

    zamowienie = kursor.fetchone()

    if zamowienie is None or zamowienie["status"] == "koszyk":
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono zamówienia")

    if zamowienie["status"] in ("dostarczone", "anulowane"):
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=409, detail=f"Zamówienie jest już {zamowienie['status']}, nie można zmienić statusu")

    obecny = zamowienie["status"]

    if dane.status == "anulowane":
        if obecny == "wysłane":
            kursor.close()
            polaczenie.close()
            raise HTTPException(status_code=409, detail="Nie można anulować wysłanego zamówienia")
    elif KOLEJNOSC_STATUSOW.index(dane.status) <= KOLEJNOSC_STATUSOW.index(obecny):
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=409, detail=f"Nie można zmienić statusu z '{obecny}' na '{dane.status}'")

    if dane.status == "anulowane":
        kursor.execute("""
            UPDATE Produkt p
            JOIN PozycjaZamowienia pz ON pz.produktID = p.produktID
            SET p.dostepnosc = p.dostepnosc + pz.ilosc
            WHERE pz.zamowienieID = %s
        """,(zamowienieID,))

    kursor.execute("""
        CALL zmien_status_zamowienia(%s, %s)
    """,(zamowienieID, dane.status))

    polaczenie.commit()            
    kursor.close()
    polaczenie.close()
    return {"zamowienieID": zamowienieID, "status": dane.status}