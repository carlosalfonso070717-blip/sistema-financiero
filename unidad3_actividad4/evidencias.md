# Evidencias · Unidad III · Actividad 4 · Visualización gráfica de información financiera

Datos usados:
- **G01 a G04 y G06:** datos de control, con `admin@balances-a.com` en Balances Empresa A, del 26 al 30 de octubre de 2026.
- **G05, G07 y G10:** conjunto de visualización (`datos_demo.md`), con Comercializadora Demo Gráficas en noviembre de 2026.

Las capturas están en `unidad3_actividad4/evidencias/` y no muestran contraseñas ni tokens.

| Caso | Comprobación | Resultado esperado | Resultado obtenido | Evidencia |
| --- | --- | --- | --- | --- |
| G01 | Banco del 26 al 30 | La línea termina en 1,800.00 | El último punto es $1,800.00 e igual a `accountBalance.closingBalance` (✓). Saldo inicial $1,000.00, ingresos $3,000.00, egresos $2,200.00 | `G01-banco-1800.png` · prueba `test_g01_banco_termina_en_1800` |
| G02 | Caja del 26 al 30 | La línea termina en -200.00 y se marca en rojo | El último punto es -$200.00. El tramo del 28 al 29 y los puntos bajo cero salen en rojo, y la cifra dice "Saldo final · números rojos" | `G02-caja-menos-200.png` · prueba `test_g02_caja_termina_en_rojo` |
| G03 | Ahorro sin movimientos | Fechas con cero o estado vacío claro; saldo final 0.00 | Aparecen los 5 días en 0.00, con el aviso "La cuenta no tuvo movimientos en el período…" y saldo final $0.00 | `G03-ahorro-sin-movimientos.png` · prueba `test_g03_ahorro_sin_movimientos` |
| G04 | Empresa completa | La línea global termina en 1,600.00 | Parte de $1,000.00 (`openingBalance`) y termina en $1,600.00 (`closingBalance`) (✓). Los 5 puntos coinciden con la tabla 5.1 | `G04-empresa-1600.png` · prueba `test_g04_empresa_completa_termina_en_1600` |
| G05 | Cambiar el período | Cambian la consulta, las etiquetas, los indicadores y las gráficas | Del 1 al 30 nov: saldo inicial $52,040.75 y 30 puntos. Del 16 al 30 nov: saldo inicial $29,952.45 y 15 puntos. Cambian la etiqueta del período, los 7 indicadores y la gráfica, y el cierre sigue siendo $52,417.79 | `G05a-periodo-noviembre-completo.png`, `G05b-periodo-16-al-30.png` · prueba `test_g05_cambiar_el_periodo_cambia_la_serie` |
| G06 | Comparar cuentas | La suma de cierres coincide con el cierre general | Banco 1,800.00 + Caja -200.00 + Ahorro 0.00 = 1,600.00 = `generalBalance.closingBalance` (✓). Caja aparece en rojo | `G06-comparar-cuentas.png` · prueba `test_g06_suma_de_cierres_igual_al_cierre_general` |
| G07 | Rol Consulta | Puede ver las gráficas y no puede escribir movimientos | `consulta@demo-graficas.com` ve Por cuenta y Empresa. `createTransaction` con su token responde `PERMISSION_DENIED`: "El rol no tiene el permiso transactions.write." | `G07-consulta-ve-graficas.png` · prueba `test_g07_consulta_ve_graficas_y_no_escribe` |
| G08 | Sin token o token inválido | No se muestran datos financieros | Con la firma del token alterada, el dashboard oculta todo y vuelve al inicio de sesión: "Tu sesión no es válida o ya venció". En el API, `UNAUTHENTICATED` y `data: null` | `G08-token-invalido.png` · prueba `test_g08_sin_token_o_token_invalido` |
| G09 | Cuenta de otra empresa | Se rechaza sin revelar información | Se forzó en el selector el id de una cuenta de Balances Empresa B. El API responde `ACCOUNT_NOT_FOUND` "Cuenta no disponible.", el mismo mensaje que para una cuenta inexistente, y no muestra ni nombre ni importes | `G09-cuenta-de-otra-empresa.png` · prueba `test_g09_cuenta_de_otra_empresa` |
| G10 | Nuevo movimiento válido | Al actualizar, la barra y el saldo cambian | Se registró un ingreso de 2,500.00 en Caja Chica el 20 nov (`g10_registrar.json`). Después de Actualizar, los ingresos pasan de $23,401.98 a $25,901.98, la barra del 20 nov sube y el saldo final pasa de $16,745.94 a $19,245.94 (✓ coincide con `accountBalance`) | `G10a-caja-chica-antes.png`, `G10b-caja-chica-despues.png` |

Después de G10, `python scripts/preparar_demo.py --password Lab-Balances-1 --reiniciar` deja el conjunto demo como en `datos_demo.md`.

## Pruebas automatizadas

```bash
python -m unittest tests.test_graficas -v
```

Son 11 pruebas `ok`. Automatizan G01, G04, G06 y G09, que son obligatorias, y además G02, G03, G05, G07 y G08. También cubren:
- El movimiento inactivo, que no participa en las series.
- El período inválido o de más de 366 días, que da `VALIDATION_ERROR`.
- El conjunto demo completo: cada uno de los 30 puntos y los saldos de las 4 cuentas coinciden con lo que calcula `scripts/preparar_demo.py` sin usar el servicio.

La suite completa (`python -m unittest discover -s tests -t .`) da 42 pruebas `ok`.
