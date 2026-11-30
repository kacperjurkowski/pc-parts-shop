from fastapi import APIRouter, HTTPException
from db import get_connection

router = APIRouter(prefix="/produkty", tags=["Produkty"])

@router.get("", summary="Lista aktwynych produktów")               #@app.get (Select) / @app.post (Insert) / @app.put (Update) / @app.delete (Delete)
def lista_produktow():
    """Zwraca wszystkie produkty z is_active = TRUE wraz z typem, ceną i dostępnością, posortowane po nazwie. Wycofane produkty nie są pokazywane."""
    
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    kursor.execute("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ, p.cena, p.dostepnosc
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
        WHERE p.is_active = TRUE
        ORDER BY p.nazwa
    """)
    produkty = kursor.fetchall()        #fetchone() | fetchmany(n) | fetchall()
    kursor.close()
    polaczenie.close()
    return produkty

@router.get("/{produktID}", summary="Szczegóły produktu")
def jeden_produkt(produktID: int):
    """Zwraca jeden aktywny produkt z typem, ceną i dostępnością. Zwraca 404, gdy produkt nie istnieje lub został wycofany."""

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ, p.cena, p.dostepnosc
        FROM Produkt p
        JOIN Typ t
        USING(typID)
        WHERE p.is_active = TRUE AND p.produktID = %s
    """, (produktID,))                  #Krotka, pojedynczy wiersz danych     
                     
    produkt = kursor.fetchone()
    kursor.close()
    polaczenie.close()
    if produkt is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono produktu")
    return produkt