from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import produkty, koszyk, zamowienia, raporty, admin, opinie, auth, konfiguracje, specyfikacje

app = FastAPI(
    title="PC Parts Shop API",
    description="Backend sklepu z podzespołami komputerowymi oraz konfiguratorem zestawów PC.",
    version="1.0.0",
)     #Tworzenie obiektu w pamięci  

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],       #adres frontendu
    allow_methods=["*"],                                                    #GET, POST, PUT, DELETE
    allow_headers=["*"],                                                    #np. Content-Type przy JSON
)
app.include_router(produkty.router)     #Połączenie backend z produkty.py
app.include_router(koszyk.router)       #Połączenie backend z koszyk.py
app.include_router(zamowienia.router)   #Połączenie backend z zamowienia.py
app.include_router(raporty.router)      #Połączenie backend z raporty.py
app.include_router(admin.router)        #Połączenie backend z admin.py
app.include_router(opinie.router)       #Połączenie backend z opinie.py
app.include_router(auth.router)         #Połączenie backend z auth.py
app.include_router(konfiguracje.router) #Połączenie backend z konfiguracje.py
app.include_router(specyfikacje.router) #Połączenie backend z specyfikacje.py