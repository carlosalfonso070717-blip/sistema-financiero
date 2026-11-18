-- Unidad II · Actividad 7 · Preparación, restauración y verificación de balances
-- Base: SQLite (financial.db). Ábrela con DB Browser for SQLite o SQLite Viewer.
-- Las fechas se guardan en UTC sin zona. Los booleanos son 1 / 0.
-- Los datos base se crean con:  python scripts/preparar_balances.py --password CLAVE

-- 1. Movimientos de referencia de la empresa A (B01)
SELECT a.name AS cuenta, t.transaction_date, t.transaction_type, t.amount,
       t.is_active, t.short_description
FROM transactions t
JOIN accounts a  ON a.id = t.account_id
JOIN companies c ON c.id = a.company_id
WHERE c.name = 'Balances Empresa A'
ORDER BY a.name, t.transaction_date;

-- 2. Conteo de filas antes y después de consultar balances (B01: consultar no escribe)
SELECT (SELECT COUNT(*) FROM transactions) AS movimientos,
       (SELECT COUNT(*) FROM accounts)     AS cuentas;

-- 3. B05: fecha de operación contra fecha de captura
SELECT t.transaction_date, t.captured_at, t.amount, t.short_description
FROM transactions t
JOIN accounts a ON a.id = t.account_id
WHERE a.name = 'Fechas';

-- 4. B07: anular un movimiento de prueba
--    Preparación: se usa la mutación AnularMovimiento (deleteTransaction).
--    Verificación:
SELECT t.amount, t.is_active, t.short_description
FROM transactions t
JOIN accounts a ON a.id = t.account_id
WHERE a.name = 'Anulable';
--    Restauración:
UPDATE transactions SET is_active = 1
WHERE short_description = 'B07 movimiento a anular';

-- 5. B08: desactivar una cuenta con movimientos válidos (no hay mutación para esto)
--    Preparación:
UPDATE accounts SET is_active = 0 WHERE name = 'Cuenta B08';
--    (consultar BalanceDeUnaCuenta con b08_cuenta.json y BalanceDeLaEmpresa con el admin de Empresa Pruebas)
--    Restauración:
UPDATE accounts SET is_active = 1 WHERE name = 'Cuenta B08';

-- 6. B09: conceptos asignados a Banco (antes y después de asignar "Otros ingresos")
SELECT c.name, ac.is_active
FROM account_concepts ac
JOIN concepts c ON c.id = ac.concept_id
JOIN accounts a ON a.id = ac.account_id
WHERE a.name = 'Banco';

-- 7. B13: el intento de CONSULTA no crea fila (debe dar 0)
SELECT COUNT(*) AS intentos_guardados
FROM transactions WHERE short_description = 'B13 intento de CONSULTA';

-- 8. B15: egreso registrado en la cuenta vacía
SELECT a.name, t.transaction_type, t.amount
FROM transactions t
JOIN accounts a ON a.id = t.account_id
WHERE a.name = 'Egreso';

-- 9. No existe tabla de balances: los balances se calculan al consultar
SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name;

-- 10. Unidad III · Actividad 2 · Idempotencia
--     Una sola fila de movimiento por llave, aunque la mutación se haya enviado dos veces.
SELECT k.key AS llave, k.transaction_id, t.amount, t.transaction_type, k.created_at
FROM idempotency_keys k
JOIN transactions t ON t.id = k.transaction_id
ORDER BY k.created_at;

SELECT COUNT(*) AS movimientos_de_la_prueba
FROM transactions WHERE short_description = 'Prueba de idempotencia';
-- Después de enviar la llave 1 dos veces y la llave 2 una vez: 2.
