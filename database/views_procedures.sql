USE sklep_pc;

-- Widok: łączna wartość każdego złożonego zamówienia (WF.30)
CREATE VIEW v_wartosc_zamowien AS
SELECT z.zamowienieID, z.uzytkownikID, z.status, z.data_zlozenia,
       SUM(pz.ilosc * pz.cena) AS kwota
FROM Zamowienie z
JOIN PozycjaZamowienia pz ON pz.zamowienieID = z.zamowienieID
WHERE z.status <> 'koszyk'
GROUP BY z.zamowienieID, z.uzytkownikID, z.status, z.data_zlozenia;

-- Procedura: zmiana statusu zamówienia przez administratora (WF.33, WF.34)
DELIMITER //
CREATE PROCEDURE zmien_status_zamowienia(
    IN p_zamowienieID INT,
    IN p_status VARCHAR(20)
)
BEGIN
    UPDATE Zamowienie
    SET status = p_status,
        updated_at = NOW()
    WHERE zamowienieID = p_zamowienieID AND status <> 'koszyk';
END //
DELIMITER ;