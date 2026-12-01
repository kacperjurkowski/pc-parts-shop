from fastapi import FastAPI
from routers import produkty, koszyk, zamowienia, raporty, admin, opinie
from routers import produkty, koszyk, zamowienia, raporty, admin, auth

app = FastAPI()     #Tworzenie obiektu w pamięci  
app.include_router(produkty.router)     #Połączenie backend z produkty.py
app.include_router(koszyk.router)       #Połączenie backend z koszyk.py
app.include_router(zamowienia.router)   #Połączenie backedn z zamowienia.py
app.include_router(raporty.router)      #Połączenie backedn z raporty.py
app.include_router(admin.router)        #Połączenie backedn z admin.py
app.include_router(opinie.router)       #Połączenie backend z opinie.py
app.include_router(admin.router)      #Połączenie backedn z admin.py
app.include_router(auth.router)      #Połączenie backedn z auth.py