import bcrypt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, EmailStr
from mysql.connector import IntegrityError
from db import get_connection

router = APIRouter(prefix="/auth", tags=["Autoryzacja"])

# --- modele danych wejściowych ---
class Rejestracja(BaseModel):
    email: EmailStr 
    haslo: str = Field(min_length=8, max_length=72)
    imie: str | None = Field(default=None, max_length=35)
    nazwisko: str | None = Field(default=None, max_length=35)
    telefon: str | None = Field(default=None, max_length=15)

class Logowanie(BaseModel):
    email: str = Field(max_length=255)
    haslo: str = Field(max_length=72)

# --- endpointy ---
@router.post("/rejestracja", summary="Zarejestruj użytkownika")
def rejestracja(dane: Rejestracja):
    """Zakłada konto użytkownika. Hasło zapisuje wyłącznie jako skrót bcrypt, a rola jest zawsze 'klient'. Zwraca 409, gdy konto z tym adresem e-mail już istnieje. Zwraca 400, gdy hasło ma więcej niż 72 bajty."""

    if len(dane.haslo.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="Hasło jest za długie")
    
    haslo_hash = bcrypt.hashpw(dane.haslo.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")        #bcrypt działa na bajtach. Wyniki z powrotem na tekst

    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    try:
        kursor.execute("""
            INSERT INTO Uzytkownik(email, haslo_hash, imie, nazwisko, telefon) VALUES (%s, %s, %s, %s, %s)
        """,(dane.email, haslo_hash, dane.imie, dane.nazwisko, dane.telefon))
        polaczenie.commit()
    except IntegrityError:
        kursor.close()
        polaczenie.close()    
        raise HTTPException(status_code=409, detail="Konto z tym adresem e-mail już istnieje")

    uzytkownikID = kursor.lastrowid

    kursor.close()
    polaczenie.close()
    return {"uzytkownikID": uzytkownikID, "email": dane.email, "rola": "klient"}

@router.post("/logowanie", summary="Zaloguj użytkownika")
def logowanie(dane: Logowanie):
    """Sprawdza e-mail i hasło (bcrypt) i zwraca ID oraz rolę użytkownika. Zwraca 401 i ten sam komunikat przy błędnym e-mailu lub haśle i 403, gdy konto jest dezaktywowane."""

    if len(dane.haslo.encode("utf-8")) > 72:
        raise HTTPException(status_code=401, detail="Nieprawidłowy e-mail lub hasło")
    
    polaczenie = get_connection()
    kursor = polaczenie.cursor(dictionary=True)

    kursor.execute("""
        SELECT uzytkownikID, haslo_hash, rola, is_active
        FROM Uzytkownik
        WHERE email = %s
    """,(dane.email,))

    uzytkownik = kursor.fetchone()

    if uzytkownik is None:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=401, detail="Nieprawidłowy e-mail lub hasło")

    if not bcrypt.checkpw(dane.haslo.encode("utf-8"), uzytkownik["haslo_hash"].encode("utf-8")):
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=401, detail="Nieprawidłowy e-mail lub hasło")

    if not uzytkownik["is_active"]:
        kursor.close()
        polaczenie.close()
        raise HTTPException(status_code=403, detail="Konto jest dezaktywowane")

    kursor.close()
    polaczenie.close()
    return {"uzytkownikID": uzytkownik["uzytkownikID"], "rola": uzytkownik["rola"]}