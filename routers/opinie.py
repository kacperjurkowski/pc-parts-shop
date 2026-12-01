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