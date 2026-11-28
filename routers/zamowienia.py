from fastapi import APIRouter
from db import get_connection

router = APIRouter(prefix="/zamowienia", tags=["Zamówienia"])

# @router.get("/{uzytkownikID}")
# def pobierz_koszyk(uzytkownik: int):
#     return