# Evidencias · Unidad III · Actividad 1 · Dashboard financiero

- **Datos:** el conjunto Banco / Caja / Ahorro de la actividad 7 (`python scripts/preparar_balances.py --password CLAVE`).
- **Usuario de demostración:** `admin@balances-a.com`.
- **Período:** del 26 al 30 de octubre de 2026.
- **Capturas:** en `unidad3_actividad1/capturas/`. No muestran contraseñas ni tokens. Las de la 01 a la 09 se tomaron con el navegador contra el API en `http://localhost:8000/dashboard/`.

## Tabla de referencia (calculada a mano en la actividad 7)

| Indicador | Valor esperado | Campo GraphQL |
| --- | --- | --- |
| Saldo inicial | $1,000.00 | `openingBalance` |
| Ingresos | $3,500.00 | `totalIncome` |
| Egresos | $2,900.00 | `totalExpense` |
| Profit | $600.00 | `profit` |
| Saldo final | $1,600.00 | `closingBalance` |
| General en rojo | No | `isInRed` |
| Cuentas en rojo | 1 de 3 (Caja) | `accountsInRed` |

## 1. Inicio de sesión

El dashboard llama a la mutación `login` real. Con una contraseña incorrecta muestra "Correo o contraseña incorrectos." y no entra.

- **Capturas:** `capturas/01-login.png` (pantalla de inicio), `capturas/02-login-incorrecto.png`.

## 2. Indicadores generales

Después del login, el dashboard consulta `generalBalance` con `Authorization: Bearer`.

**Resultado:** saldo final $1,600.00; saldo inicial $1,000.00; ingresos $3,500.00; egresos $2,900.00; profit $600.00. Coinciden con la tabla de referencia y con GraphiQL.

**Riesgo:** "Saldo general: Sin números rojos" y "Cuentas en números rojos: 1 de 3 cuentas · En rojo: Caja". La empresa está en positivo y aun así hay una cuenta en rojo.

- **Captura:** `capturas/03-indicadores.png`

## 3. Detalle por cuenta

La tabla muestra `generalBalance.accounts` del mismo resultado:

| Cuenta | Saldo inicial | Ingresos | Egresos | Profit | Saldo final | Riesgo |
| --- | --- | --- | --- | --- | --- | --- |
| Banco | $1,000.00 | $3,000.00 | $2,200.00 | $800.00 | $1,800.00 | OK |
| Caja | $0.00 | $500.00 | $700.00 | -$200.00 | -$200.00 | Números rojos |
| Ahorro | $0.00 | $0.00 | $0.00 | $0.00 | $0.00 | OK |

- **Captura:** `capturas/04-detalle.png`

## 4. Cambio de fechas

Del 28 al 28 de octubre, el período del encabezado cambia a "Del 28/10/2026 al 28/10/2026". El profit es -$1,000.00, pero el saldo final es $2,300.00 y el saldo general sigue "Sin números rojos": un profit negativo no es lo mismo que estar en números rojos.

Con la fecha inicial posterior a la final, el dashboard muestra "La fecha inicial (fromDate) no puede ser posterior a la fecha final (toDate)." y **no** llama al API.

- **Capturas:** `capturas/05-cambio-fechas.png`, `capturas/06-fechas-invertidas.png`

## 5. Casos de error

| Caso | Cómo se provocó | Qué muestra el dashboard |
| --- | --- | --- |
| Token inválido | En las herramientas del navegador (F12 → Application → Session Storage) se cambiaron letras del token y se pulsó Actualizar | Regresa al login con "Tu sesión no es válida o ya venció. Inicia sesión de nuevo." |
| Sin permiso | Con Ana se retiró `transactions.read` del rol CONSULTA (`RetirarLecturaDeMovimientos`) y se entró con `consulta@balances-a.com` | "Acceso denegado · Tu rol no tiene permiso para ver los balances de la empresa…", sin números en cero ni datos |
| Empresa sin cuentas | Login con `admin@balances-vacia.com` | Indicadores en $0.00 y el mensaje "La empresa no tiene cuentas registradas…" en lugar de la tabla |

- **Capturas:** `capturas/07-token-invalido.png`, `capturas/08-sin-permiso.png`, `capturas/09-empresa-vacia.png`

Después del caso "sin permiso", el permiso se restauró con `RestaurarLecturaDeMovimientos`.

## 6. Pruebas automatizadas

```bash
python -m unittest discover -s tests -t . -v
```

Verifican que el dashboard se sirve en `/dashboard/`, que consulta `generalBalance` con `Bearer`, que no envía `actorCompanyUserId` y que no trae importes fijos ni secretos. También se corren las pruebas de balances y de E07.

- **Captura:** `capturas/10-pruebas.png` (salida de la terminal; deben salir 11 pruebas `ok`).
