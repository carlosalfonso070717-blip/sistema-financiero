# Guion de la demostración · Dashboard financiero

**Duración:** 5 a 7 minutos.

**Antes de empezar:**
- El API ya está encendido (`python -m uvicorn app.main:app --reload`).
- La base ya tiene los datos de la actividad 7.
- Abrir `http://localhost:8000/dashboard/` en el navegador.

## 1. Login con un usuario real

Iniciar sesión con `admin@balances-a.com`. Explicar que el dashboard llama a la mutación `login`, recibe un JWT y lo envía en `Authorization: Bearer` en cada consulta. La empresa sale del token, no de un campo que escriba el usuario.

## 2. Apertura del dashboard

Recorrer la pantalla de arriba hacia abajo:
1. **Encabezado:** empresa, MXN y período.
2. **Controles:** las fechas del período.
3. **Indicadores:** el saldo final como número principal.
4. **Riesgo.**
5. **Detalle por cuenta.**

## 3. Indicadores del período (26 al 30 de octubre)

Leer los indicadores: saldo inicial $1,000.00, ingresos $3,500.00, egresos $2,900.00, profit $600.00 y saldo final $1,600.00. Abrir GraphiQL con la operación `BalanceDeLaEmpresa` para mostrar que los números son los mismos: el dashboard no calcula nada, solo muestra `generalBalance`.

## 4. Una cuenta en rojo con el total en positivo

Señalar el bloque de riesgo: el saldo general dice "Sin números rojos", pero hay 1 de 3 cuentas en rojo (Caja, -$200.00, con la fila resaltada). Son dos preguntas distintas (`isInRed` y `accountsInRed`).

## 5. Cambio de fechas

1. Cambiar a 28/10/2026 – 28/10/2026 y pulsar **Actualizar**.
2. Mostrar que el período del encabezado cambia y que el profit es -$1,000.00, mientras el saldo final ($2,300.00) sigue positivo.
3. Poner la fecha inicial después de la final para mostrar el mensaje de validación.

## 6. Cierre (si hay tiempo)

Mostrar el acceso denegado con el usuario de consulta sin `transactions.read`, y **Cerrar sesión**, que borra el token y regresa al login.
