# Saldo inicial, profit, saldo final y números rojos

Período consultado: del 26 al 30 de octubre de 2026 (días completos, UTC). Todas las cantidades están en MXN.

## Banco

| Concepto | Cálculo | Importe |
| --- | --- | --- |
| Saldo inicial | Ingreso de apertura del 25, anterior al período | 1,000.00 |
| Ingresos del período | Cobro de servicios del 26 | 3,000.00 |
| Egresos del período | Renta del 27 (1,200.00) + materiales del 28 (1,000.00) | 2,200.00 |
| Profit | 3,000.00 − 2,200.00 | 800.00 |
| Saldo final | 1,000.00 + 800.00 | 1,800.00 |
| ¿En rojo? | 1,800.00 < 0 | No |

El **saldo inicial** no lo envía el cliente: se calcula con los movimientos anteriores al 26. El ingreso del 25 entra en el saldo inicial y **no** vuelve a sumarse en los ingresos del período.

El **profit** (800.00) y el **saldo final** (1,800.00) son distintos porque la cuenta ya tenía 1,000.00 al empezar. El profit solo mide lo que pasó dentro del período; el saldo final suma lo que ya había.

Si se consulta Banco solo el día 28, el saldo inicial es 2,800.00 (1,000 + 3,000 − 1,200) y ese día hay un egreso de 1,000.00. El profit del día es **−1,000.00**, pero el saldo final sigue siendo **1,800.00** y la cuenta no está en rojo. Un profit negativo no significa que la cuenta esté en números rojos.

## Caja

| Concepto | Cálculo | Importe |
| --- | --- | --- |
| Saldo inicial | Sin movimientos antes del 26 | 0.00 |
| Ingresos del período | Venta de contado del 26 | 500.00 |
| Egresos del período | Pago de insumos del 29 | 700.00 |
| Profit | 500.00 − 700.00 | −200.00 |
| Saldo final | 0.00 + (−200.00) | −200.00 |
| ¿En rojo? | −200.00 < 0 | **Sí** |

Caja está en **números rojos** porque su saldo final es menor que cero. Aquí profit y saldo final coinciden, porque la cuenta empezó en cero.

## El balance general

La suma de las tres cuentas (Banco, Caja y Ahorro, que no tiene movimientos y aparece en ceros) da un saldo final de **1,600.00**, así que la empresa **no** está en rojo (`isInRed: false`). Aun así, `accountsInRed` es **1**, porque Caja tiene −200.00.

Son dos preguntas distintas: un total positivo puede esconder una cuenta negativa, y por eso el balance general reporta los dos datos.

Cero no cuenta como números rojos: Ahorro, con 0.00, tiene `isInRed: false`.
