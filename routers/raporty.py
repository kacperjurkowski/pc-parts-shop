from fastapi import APIRouter            
from db import get_connection

router = APIRouter(prefix="/raporty", tags=["Raporty"])      

# --- endpointy ---
@router.get("/bestsellery", summary="Najlepiej sprzedające się produkty")
def bestsellery():
    """Zwraca 5 produktów z największą liczbą sprzedanych sztuk wraz z typem. Pomija koszyki i anulowane zamówienia. Przy remisie decyduje kolejność alfabetyczna nazwy."""              #UZPEŁNIJ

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