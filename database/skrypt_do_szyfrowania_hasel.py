import bcrypt
for i in range(10): #Zmienić range w zależności od ilości danych
    print(bcrypt.hashpw(b"Haslo1234", bcrypt.gensalt()).decode())