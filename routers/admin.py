from fastapi import APIRouter, HTTPException
from db import get_connection

router = APIRouter(prefix="/admin", tags=["Administrator"])

@router.get("/produkty/niski-stan", summary="Niski stan produktu")
def niski_stan(prog: int=5):
    """Zwraca aktywne produkty, których dostępność jest mniejsza niż prog = 5, od najmniejszego stanu. Wycofane produkty są pomijane. Gdy wszystkich produktów jest dość, zwraca pustą listę."""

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

@router.put("/produkty/{produktID}/wycofaj", summary="Wycofanie z oferty")
def wycofanie_produktu(produktID: int):
    """Ustawia is_active = FALSE: produkt znika z katalogu i nie można go dodać do koszyka, ale zostaje w historii zamówień. Zwraca 404, gdy produkt nie istnieje, i 409, gdy jest już wycofany."""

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
