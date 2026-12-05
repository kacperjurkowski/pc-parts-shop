from fastapi import APIRouter, HTTPException
from typing import Literal  
from db import get_connection

router = APIRouter(prefix="/produkty", tags=["Produkty"])

# --- modele danych wejściowych ---
SORTOWANIE = {
    "nazwa":         "p.nazwa",
    "cena_rosnaco":  "p.cena ASC, p.nazwa",
    "cena_malejaco": "p.cena DESC, p.nazwa",
}

# --- endpointy ---
@router.get("", summary="Lista aktwynych produktów")               #@app.get (Select) / @app.post (Insert) / @app.put (Update) / @app.delete (Delete)
def lista_produktow(typ: str | None = None, cena_min: float | None = None, cena_max: float | None = None, sortuj: Literal["nazwa", "cena_rosnaco", "cena_malejaco"] = "nazwa",):
    """Zwraca aktywne produkty z typem, ceną i dostępnością. Opcjonalnie filtruje po typie i zakresie ceny oraz sortuje po nazwie lub cenie. Bez parametrów zwraca wszystkie aktywne produkty po nazwie. Zwraca 400, gdy cena_min jest większa niż cena_max."""
    
    if cena_min is not None and cena_max is not None and cena_min > cena_max:
        raise HTTPException(status_code=400, detail="cena_min nie może być większa niż cena_max")

    warunki = ["p.is_active = TRUE"]
    wartosci = []

    if typ is not None:
        warunki.append("t.rodzaj = %s")
        wartosci.append(typ)
    if cena_min is not None:
        warunki.append("p.cena >= %s")
        wartosci.append(cena_min)
    if cena_max is not None:
        warunki.append("p.cena <= %s")
        wartosci.append(cena_max)

    zapytanie = ("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ, p.cena, p.dostepnosc
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
    """)

    zapytanie += " WHERE " + " AND ".join(warunki)
    zapytanie += " ORDER BY " + SORTOWANIE[sortuj]

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)
    kursor.execute(zapytanie, wartosci)
    produkty = kursor.fetchall()                    #fetchone() | fetchmany(n) | fetchall()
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