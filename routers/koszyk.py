from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from db import get_connection

router = APIRouter(prefix="/koszyk", tags=["Koszyk"])

# --- modele danych wejściowych ---
class DodajDoKoszyka(BaseModel):
    produktID: int                                  #Pole wymagane, musi być liczbą całkowitą
    ilosc: int = Field(default=1, gt=0)             #Domyślnie ustawiona na 1, musi być większa od zera

class ZmienIlosc(BaseModel):
    ilosc: int = Field(gt = 0)

# --- endpointy ---
@router.get("/{uzytkownikID}", summary="Pobierz koszyk użytkownika")
def pobierz_koszyk(uzytkownikID: int):
    """Zwraca zamówienie ze statusem 'koszyk' z aktualnymi cenami z tabeli Produkt oraz łączną wartość. Gdy użytkownik nie ma koszyka, zwraca pustą listę i sumę 0."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT p.produktID, p.nazwa, pz.ilosc * p.cena AS wartosc, pz.ilosc
        FROM Zamowienie z
        JOIN PozycjaZamowienia pz ON pz.zamowienieID = z.zamowienieID
        JOIN Produkt p ON p.produktID = pz.produktID
        WHERE z.uzytkownikID = %s AND z.status = 'koszyk'
    """, (uzytkownikID,))

    pozycje = kursor.fetchall()
    kursor.close()
    polaczenie.close()

    suma = sum(pozycja["wartosc"] for pozycja in pozycje)
    return {"pozycje": pozycje, "suma": suma}

@router.post("/{uzytkownikID}/pozycje", summary="Dodaj produkt do koszyka")
def dodaj_do_koszyka(uzytkownikID: int, dane: DodajDoKoszyka):
    """Dodaje produkt do koszyka użytkownika. Gdy użytkownik nie ma koszyka, tworzy zamówienie ze statusem 'koszyk'. Gdy produkt już jest w koszyku, zwiększa jego ilość. Zwraca 404, gdy użytkownik albo produkt nie istnieje lub został wycofany i 403, gdy konto jest dezaktywowane.."""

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
        SELECT produktID 
        FROM Produkt
        WHERE produktID = %s AND is_active = TRUE
    """, (dane.produktID,))
    if kursor.fetchone() is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")

    kursor.execute("""
        SELECT zamowienieID FROM Zamowienie
        WHERE uzytkownikID = %s AND status = 'koszyk'
    """, (uzytkownikID,))
    koszyk = kursor.fetchone()
    if koszyk is None:
        kursor.execute("INSERT INTO Zamowienie (uzytkownikID) VALUES (%s)", (uzytkownikID,))
        zamowienieID = kursor.lastrowid
    else:
        zamowienieID = koszyk["zamowienieID"]

    kursor.execute("""
        INSERT INTO PozycjaZamowienia (zamowienieID, produktID, ilosc)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE ilosc = ilosc + %s
    """, (zamowienieID, dane.produktID, dane.ilosc, dane.ilosc))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"zamowienieID": zamowienieID, "produktID": dane.produktID, "dodano": dane.ilosc}


@router.put("/{uzytkownikID}/pozycje/{produktID}", summary="Zmień ilość produktu w koszyku")
def zmien_ilosc(uzytkownikID: int, produktID: int, dane: ZmienIlosc):
    """Ustawia dokładną liczbę sztuk produktu w koszyku poprzez nadpisanie wartości. Zwraca 404, gdy produktu nie ma w koszyku."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT pz.pozycjaZamowieniaID
        FROM PozycjaZamowienia pz
        JOIN Zamowienie z ON z.zamowienieID = pz.zamowienieID
        WHERE z.uzytkownikID = %s AND z.status = 'koszyk' AND pz.produktID = %s
    """, (uzytkownikID, produktID))
    pozycja = kursor.fetchone()

    if pozycja is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Produktu nie ma w koszyku")

    kursor.execute("""
        UPDATE PozycjaZamowienia 
        SET ilosc = %s
        WHERE pozycjaZamowieniaID = %s
    """, (dane.ilosc, pozycja["pozycjaZamowieniaID"]))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"produktID": produktID, "ilosc": dane.ilosc}

@router.delete("/{uzytkownikID}/pozycje/{produktID}", summary="Usuń produkt z koszyka")
def usun_z_koszyka(uzytkownikID: int, produktID: int):
    """Usuwa pozycję produktu z koszyka użytkownika. Pusty koszyk zostaje i zostanie użyty przy kolejnym dodaniu produktu. Zwraca 404, gdy produktu nie ma w koszyku użytkownika."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT pz.pozycjaZamowieniaID
        FROM PozycjaZamowienia pz
        JOIN Zamowienie z ON z.zamowienieID = pz.zamowienieID
        WHERE z.uzytkownikID = %s AND z.status = 'koszyk' AND pz.produktID = %s
    """, (uzytkownikID, produktID))
    pozycja = kursor.fetchone()

    if pozycja is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=404, detail="Produktu nie ma w koszyku")
    
    kursor.execute("""
        DELETE FROM PozycjaZamowienia
        WHERE pozycjaZamowieniaID = %s
    """, (pozycja["pozycjaZamowieniaID"],))

    polaczenie.commit()
    kursor.close()
    polaczenie.close()
    return {"usunieto": produktID}
