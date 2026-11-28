from fastapi import APIRouter
from db import get_connection

router = APIRouter(prefix="/koszyk", tags=["Koszyk"])

@router.get("/{uzytkownikID}")
def pobierz_koszyk(uzytkownikID: int):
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

@router.put("/{uzytkownikID}/pozycje")
def dodaj_produkt():
