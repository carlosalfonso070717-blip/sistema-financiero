# Evidencias · Unidad III · Actividad 2 · Dashboard administrativo

- **Datos:** los de la actividad 7 (`python scripts/preparar_balances.py --password CLAVE`), empresa "Balances Empresa A".
- **Usuario con escritura:** `admin@balances-a.com`, rol ADMINISTRADOR, que tiene `company.users.write`, `accounts.write` y `concepts.write`.
- **Usuario de solo consulta:** `consulta@balances-a.com`, rol CONSULTA, que solo tiene permisos `.read`.
- **Capturas:** en `unidad3_actividad2/capturas/`. No muestran contraseñas ni tokens.

## Parte 1 · Idempotencia de `createTransaction`

**Cómo funciona:**
- **Llave:** la mutación recibe `idempotencyKey`.
- **Guardado:** la tabla `idempotency_keys` guarda la empresa, la operación, la llave, el hash SHA-256 del cuerpo y el id del movimiento, con índice único `(company_id, operation, key)`.
- **Mismo commit:** la llave y el movimiento se confirman en el mismo `COMMIT`.

| Prueba | Variables | Resultado esperado |
| --- | --- | --- |
| 1er envío de `MovimientoIdempotente` | `variables/balances/idempotencia_llave_1.json` | Crea el movimiento y devuelve su `id` |
| 2º envío, misma llave | `idempotencia_llave_1.json` otra vez | Devuelve **el mismo `id`**; no se inserta otra fila |
| Otra llave, mismo monto | `idempotencia_llave_2.json` | Devuelve **otro `id`**: es un segundo movimiento legítimo |
| Misma llave con otro monto | `idempotencia_llave_1.json` con `"amount": "250.00"` | Error `IDEMPOTENCY_KEY_REUSED`: "La llave de idempotencia ya se usó con otros datos." |

**Comprobación en la base (`comprobaciones_balances.sql`, sección 10):** hay una fila en `idempotency_keys` por llave, y `movimientos_de_la_prueba` = 2.

**Capturas:** `capturas/09-idempotencia-1.png` y `capturas/10-idempotencia-2.png`, las dos con el mismo `id`, más `capturas/11-idempotencia-sql.png`.

**Prueba automatizada:** `tests/test_idempotencia.py`. Además de lo anterior, simula dos peticiones simultáneas con la misma llave: el índice único rechaza la segunda al hacer commit, y esa petición devuelve el movimiento de la primera.

## Parte 2 · Dashboard administrativo

| Captura | Qué muestra | Regla |
| --- | --- | --- |
| `01-usuarios.png` | Tabla de `companyUsers`: nombre, correo, rol, administrador principal y estado. Conteos: 2 activos, 1 administrador principal, 1 inactivo. Luis Contador quedó **Inactivo** y su fila sigue | La lista es de la empresa de la sesión; la baja es lógica |
| `02-cuentas.png` | Tabla de `accounts` con la cuenta nueva "Banco Nómina" (Débito, BBVA, CLABE •••• 7890) | Alta persistida; la CLABE se enmascara |
| `03-conceptos.png` | Catálogo con el concepto nuevo "Mantenimiento" (Egreso) y el panel de la cuenta "Banco Nómina" con ese concepto asignado | Alta y asignación persistidas en `account_concepts` |
| `04-confirmar-baja.png` | Confirmación de la baja: "dejará de operar… su historial se conserva" | La baja no borra la fila |
| `05-correo-duplicado.png` | Alta con `LUIS@balances-a.com`: "El correo electrónico ya está registrado." | El error del API se lee en la pantalla |
| `06-concepto-ya-asignado.png` | Asignar "Mantenimiento" otra vez: "El concepto ya está asignado a esta cuenta." | El duplicado lo rechaza el servidor |
| `07-solo-consulta-usuarios.png` | Con `consulta@balances-a.com`: la tabla se ve, sin "Nuevo usuario" ni la columna de acciones | Sin permiso de escritura no se dibujan las altas |
| `08-solo-consulta-conceptos.png` | Con `consulta@balances-a.com`: catálogo y conceptos de la cuenta, sin "Nuevo concepto", "Asignar" ni "Quitar" | Sin `concepts.write` solo se lee |

Después de quitar "Mantenimiento" de la cuenta, el concepto sigue en el catálogo y ya no aparece entre los permitidos de la cuenta.

**Prueba automatizada:** `tests/test_admin.py`. Verifica:
- Permisos de la sesión, y que las lecturas solo devuelvan la empresa del token.
- Que la contraseña no es un campo consultable.
- Correo duplicado y baja lógica.
- Que no se puede desactivar al administrador principal.
- La validación de la CLABE.

```bash
python -m unittest discover -s tests -t . -v
```
Deben salir 25 pruebas `ok`.

## Boceto

La pantalla sigue el wireframe de la figura 9 de la actividad: menú a la izquierda, título, búsqueda, acción principal y tabla. No cambió respecto a esa figura, así que no se entrega un boceto nuevo.
