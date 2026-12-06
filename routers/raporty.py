from fastapi import APIRouter            
from db import get_connection

router = APIRouter(prefix="/raporty", tags=["Raporty"])      

# --- endpointy ---
@router.get("/bestsellery", summary="Najlepiej sprzedające się produkty")
def bestsellery():
    """Zwraca 5 produktów z największą liczbą sprzedanych sztuk wraz z typem. Pomija koszyki i anulowane zamówienia. Przy remisie decyduje kolejność alfabetyczna nazwy."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT p.nazwa, t.rodzaj AS typ, SUM(pz.ilosc) AS sprzedano_sztuk
        FROM PozycjaZamowienia pz
        JOIN Zamowienie z ON z.zamowienieID = pz.zamowienieID
        JOIN Produkt p ON p.produktID = pz.produktID
        JOIN Typ t ON t.typID = p.typID
        WHERE z.status NOT IN ('koszyk', 'anulowane')
        GROUP BY p.produktID, p.nazwa, t.rodzaj
        ORDER BY sprzedano_sztuk DESC, p.nazwa
        LIMIT 5
    """)

    lista = kursor.fetchall()

    kursor.close()
    polaczenie.close()
    return lista

@router.get("/ranking-opinii", summary="Ranking produktów według opinii")
def ranking_opinii():
    """Zwraca średnią ocenę i liczbę opinii dla produktów posiadających co najmniej 3 opinie, posortowane od najwyżej ocenianych."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ, ROUND(AVG(o.ocena), 2) AS srednia, COUNT(o.produktID) AS liczba_opinii
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
        JOIN Opinia o ON o.produktID = p.produktID
        GROUP BY p.produktID, p.nazwa, t.rodzaj
        HAVING COUNT(*) >= 3
        ORDER BY srednia DESC, p.nazwa
    """)

    lista = kursor.fetchall()

    kursor.close()
    polaczenie.close()
    return lista