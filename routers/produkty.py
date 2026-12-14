from fastapi import APIRouter, HTTPException, Query
from typing import Literal  
from db import get_connection

router = APIRouter(prefix="/produkty", tags=["Produkty"])

# --- stałe ---
SORTOWANIE = {
    "nazwa":         "p.nazwa",
    "cena_rosnaco":  "p.cena ASC, p.nazwa",
    "cena_malejaco": "p.cena DESC, p.nazwa",
    "ocena":         "srednia_ocena DESC, p.nazwa",
}

ROZMIAR_STRONY = 20

# --- endpointy ---
@router.get("", summary="Lista aktywnych produktów z filtrami")               #@app.get (Select) / @app.post (Insert) / @app.put (Update) / @app.delete (Delete)
def lista_produktow(typ: str | None = None, cena_min: float | None = Query(default=None, ge=0), cena_max: float | None = Query(default=None, ge=0), socket: str | None = None, typ_ram: str | None = None, interfejs_dysku: str | None = None,sortuj: Literal["nazwa", "cena_rosnaco", "cena_malejaco", "ocena"] = "nazwa", strona: int = Query(default=1, ge=1)):
    """Zwraca aktywne produkty z typem, ceną, dostępnością i średnią ocen. Opcjonalnie filtruje po typie i zakresie ceny (cena_min, cena_max) oraz parametrach technicznych: socket (procesory i płyty główne), typ_ram (procesory, płyty główne, RAM) i interfejs_dysku (płyty główne i dyski). Sortuje po nazwie, cenie rosnąco lub malejąco albo po średniej ocenie. Wyniki są dzielone na strony po 20 produktów. Bez parametrów zwraca pierwszą stronę aktywnych produktów posortowanych po nazwie. Zwraca 400, gdy cena_min jest większa niż cena_max, i 422 dla ceny ujemnej lub strony mniejszej niż 1."""
    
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
    if socket is not None:
        warunki.append("(sp.socket = %s OR sply.socket = %s)")
        wartosci.extend([socket, socket])
    if typ_ram is not None:
        warunki.append("(sp.typRAM = %s OR sply.typRAM = %s OR sram.typRAM = %s)")
        wartosci.extend([typ_ram, typ_ram, typ_ram])
    if interfejs_dysku is not None:
        warunki.append("(sply.typInterfejsuDysku = %s OR sd.typInterfejsuDysku = %s)")
        wartosci.extend([interfejs_dysku, interfejs_dysku])

    zapytanie = ("""
        SELECT p.produktID, p.nazwa, t.rodzaj AS typ, p.cena, p.dostepnosc, ROUND(AVG(o.ocena), 2) AS srednia_ocena
        FROM Produkt p
        JOIN Typ t ON t.typID = p.typID
        LEFT JOIN Opinia o ON o.produktID = p.produktID
        LEFT JOIN SpecyfikacjaProcesor sp ON sp.produktID = p.produktID
        LEFT JOIN SpecyfikacjaPlyty sply ON sply.produktID = p.produktID
        LEFT JOIN SpecyfikacjaRAM sram ON sram.produktID = p.produktID
        LEFT JOIN SpecyfikacjaDysku sd ON sd.produktID = p.produktID
    """)

    zapytanie += " WHERE " + " AND ".join(warunki)
    zapytanie += " GROUP BY p.produktID, p.nazwa, t.rodzaj, p.cena, p.dostepnosc"
    zapytanie += " ORDER BY " + SORTOWANIE[sortuj]
    zapytanie += " LIMIT %s OFFSET %s"
    wartosci.extend([ROZMIAR_STRONY, (strona - 1) * ROZMIAR_STRONY])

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