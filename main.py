from fastapi import FastAPI
from routers import produkty, koszyk, zamowienia

app = FastAPI()     #Tworzenie obiektu w pamięci  
app.include_router(produkty.router)     #Połączenie backend z produkty.py
app.include_router(koszyk.router)       #Połączenie backend z koszyk.py
app.include_router(zamowienia.router)   #Połączenie backedn z zamowienia.py