from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import produkty, koszyk, zamowienia, raporty, admin, opinie, auth

app = FastAPI()     #Tworzenie obiektu w pamięci  

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],       #adres frontendu
    allow_methods=["*"],                                                    #GET, POST, PUT, DELETE
    allow_headers=["*"],                                                    #np. Content-Type przy JSON
)
app.include_router(produkty.router)     #Połączenie backend z produkty.py
app.include_router(koszyk.router)       #Połączenie backend z koszyk.py
app.include_router(zamowienia.router)   #Połączenie backedn z zamowienia.py
app.include_router(raporty.router)      #Połączenie backedn z raporty.py
app.include_router(admin.router)        #Połączenie backedn z admin.py
app.include_router(opinie.router)       #Połączenie backend z opinie.py
app.include_router(auth.router)         #Połączenie backedn z auth.py