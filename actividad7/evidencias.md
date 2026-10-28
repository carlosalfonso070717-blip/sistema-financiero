# Evidencias · Unidad II · Actividad 7 · Balances

- **Datos:** creados con `python scripts/preparar_balances.py --password CLAVE` (cinco empresas de prueba).
- **Operaciones:** las del bloque "Actividad 7" de `operaciones.graphql`, con las variables de `variables/balances/`.
- **Token:** cada consulta usa el token de la empresa indicada en el encabezado `Authorization: Bearer ...`. El token no aparece completo en las capturas.
- **Fechas:** UTC. Período de referencia: del 26 al 30 de octubre de 2026.
- **Capturas:** en `evidencias7/`.

| Caso | Prueba | Resultado obtenido | Regla comprobada |
| --- | --- | --- | --- |
| B01 | `BalanceDeUnaCuenta` con Banco, Caja y Ahorro, y `BalanceDeLaEmpresa` del 26 al 30 (Empresa A) | Banco: 1000.00 / 3000.00 / 2200.00 / profit 800.00 / saldo 1800.00 / no en rojo. Caja: 0.00 / 500.00 / 700.00 / −200.00 / −200.00 / en rojo. Ahorro: todo en 0.00, no en rojo. General: 1000.00 / 3500.00 / 2900.00 / 600.00 / 1600.00, `isInRed: false`, `accountsInRed: 1`. El conteo de filas de `transactions` no cambió | Los balances salen de los movimientos y consultarlos no escribe nada |
| B02 | Banco solo el 28 (`b02_banco_dia_28.json`) | Saldo inicial 2800.00, ingresos 0.00, egresos 1000.00, profit −1000.00, saldo final 1800.00, `isInRed: false` | Un profit negativo del día no implica saldo final negativo |
| B03 | `BalanceDeLaEmpresa` con el admin de la Empresa Sin Cuentas | `accounts: []`, todos los importes en 0.00, `accountsInRed: 0`, `isInRed: false` | Una empresa sin cuentas devuelve ceros, no errores ni nulos |
| B04 | Cuenta Limites (movimientos de 1.00 el 25 a las 23:59:59, 2.00 el 26 a las 00:00:00, 4.00 el 30 a las 23:59:59 y 8.00 el 31 a las 00:00:00) | Saldo inicial 1.00, ingresos 6.00, saldo final 7.00; el 8.00 del 31 quedó fuera | El período cubre días completos: [26 00:00, 31 00:00) |
| B05 | `RegistrarMovimientoConFecha` en Fechas con `transactionDate` del 27 y luego `BalanceDeUnaCuenta` solo del 27 | `transactionDate` = 27 a las 12:00 UTC y `capturedAt` = fecha de captura (posterior). El balance del 27 incluye los 250.00 | El balance usa la fecha de operación, no la de captura |
| B06 | Cuenta Centavos (ingresos de 0.10 y 0.20, egreso de 0.30) | Ingresos 0.30, egresos 0.30, profit 0.00, saldo 0.00, no en rojo | Se suma con Decimal: no aparece 0.30000000000000004 |
| B07 | `AnularMovimiento` con `b07_anular.json` sobre Anulable (100.00 + 50.00) | Antes: 150.00. Después de anular el de 50.00: 100.00. Restaurado con el SQL de `comprobaciones_balances.sql`: 150.00 | Un movimiento inactivo deja de participar; los demás se conservan |
| B08 | SQL `UPDATE accounts SET is_active = 0` en Cuenta B08 | La cuenta sigue en el balance con `isActive: false` y saldo 300.00; el general de la empresa no cambia. Restaurada con SQL | Desactivar una cuenta no borra su historial |
| B09 | `AsignarOtroConcepto` (Otros ingresos → Banco) | El balance general de la Empresa A es idéntico antes y después | Asignar conceptos no duplica importes: el tipo sale del movimiento |
| B10 | `BalanceDeLaEmpresa` con fechas invertidas y con 2026-02-30 | Invertidas: error "fromDate no puede ser posterior a toDate.". Fecha inexistente: error de validación del escalar `Date`. En ambos casos `data: null` | Fechas inválidas no devuelven un balance calculado |
| B11 | Las dos consultas sin token, con token alterado y con token vencido | "Falta el token en el encabezado Authorization." / "El token no es válido o ya venció." | Sin una sesión válida no hay acceso a los balances |
| B12 | `BalanceDeUnaCuenta` con el token de A y el id de Cuenta B (`b12_cuenta_ajena.json`); luego `BalanceDeLaEmpresa` de A | "Cuenta no disponible." con `data: null`, sin nombre ni importes de B. El general de A solo trae Ahorro, Banco y Caja | Un token de una empresa no revela datos de otra |
| B13 | Token de consulta@balances-a.com: `BalanceDeLaEmpresa` y luego `RegistrarMovimientoConFecha` (`b13_registrar.json`) | Lee el balance (saldo final 1600.00). La captura responde "El rol no tiene el permiso transactions.write." y la consulta SQL 7 devuelve 0 filas | CONSULTA puede leer balances pero no registrar |
| B14 | `RetirarLecturaDeMovimientos` (CONSULTA sin transactions.read); repetir las dos consultas con el mismo token de consulta; `RestaurarLecturaDeMovimientos` | Las dos consultas responden "El rol no tiene el permiso transactions.read."; tras restaurar, vuelven a funcionar | Los permisos se leen en cada petición: el mismo token pierde el acceso |
| B15 | Empresa Rojos: `RegistrarMovimientoConFecha` con egreso de 50.00 (`b15_registrar.json`) y luego las dos consultas | Se guarda. Cuenta Egreso: saldo −50.00, `isInRed: true`. General: saldo −50.00, `isInRed: true`, `accountsInRed: 1` | Se permite el saldo negativo y el backend lo informa |

## Pruebas automatizadas (B01, B02, B04, B06 y B12)

```bash
python -m unittest discover -s tests -t . -v
```

Resultado: 7 pruebas `ok` (5 de balances y 2 de E07). Los resultados esperados están escritos a mano en `tests/test_balances.py` a partir de la tabla de referencia; no se calculan con el servicio.

**Captura:** `evidencias7/pruebas.png`
