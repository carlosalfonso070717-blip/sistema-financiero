# Datos de demostración · Unidad III · Actividad 4

Hay dos conjuntos: uno chico para comprobar las fórmulas (control) y uno amplio para interpretar tendencias (visualización). Todos los datos son ficticios y todos los importes usan `Decimal` con dos decimales.

## 1. Datos de control

Son los datos de la actividad de balances, que crea `scripts/preparar_balances.py`.

| Concepto | Valor |
| --- | --- |
| Empresa | Balances Empresa A |
| Usuario | `admin@balances-a.com` |
| Período | Del 26 al 30 de octubre de 2026 |

| Cuenta | Fecha | Tipo | Importe |
| --- | --- | --- | ---: |
| Banco | 25 oct | Ingreso anterior al período | 1,000.00 |
| Banco | 26 oct | Ingreso | 3,000.00 |
| Banco | 27 oct | Egreso | 1,200.00 |
| Banco | 28 oct | Egreso | 1,000.00 |
| Caja | 26 oct | Ingreso | 500.00 |
| Caja | 29 oct | Egreso | 700.00 |
| Ahorro | Sin movimientos | — | 0.00 |

Serie global esperada:

| Fecha | Ingresos | Egresos | Net | Saldo acumulado |
| --- | ---: | ---: | ---: | ---: |
| 26 oct | 3,500.00 | 0.00 | 3,500.00 | 4,500.00 |
| 27 oct | 0.00 | 1,200.00 | -1,200.00 | 3,300.00 |
| 28 oct | 0.00 | 1,000.00 | -1,000.00 | 2,300.00 |
| 29 oct | 0.00 | 700.00 | -700.00 | 1,600.00 |
| 30 oct | 0.00 | 0.00 | 0.00 | 1,600.00 |

Saldos de cierre esperados:
- **Inicial global:** 1,000.00.
- **Final global:** 1,600.00.
- **Banco:** termina en 1,800.00.
- **Caja:** termina en -200.00 (en rojo).
- **Ahorro:** termina en 0.00.

## 2. Datos de visualización

`scripts/preparar_demo.py` crea la empresa con una semilla fija (`20261130`), así que cada ejecución produce exactamente los mismos movimientos.

- **Empresa ficticia:** Comercializadora Demo Gráficas.
- **Usuarios:**
  - `admin@demo-graficas.com`: ADMINISTRADOR.
  - `consulta@demo-graficas.com`: CONSULTA, para G07.
- **Período principal:** del 1 al 30 de noviembre de 2026 (30 días).
- **Movimientos anteriores:** 5, del 26 al 31 de octubre de 2026.

### Cuentas y conceptos

| Cuenta | Tipo | Conceptos asignados |
| --- | --- | --- |
| Banco Operativo | DEBIT | Los 6 conceptos |
| Caja Chica | CASH | Ventas de mostrador, Proveedores, Servicios y renta |
| Tarjeta Corporativa | CREDIT | Proveedores, Servicios y renta |
| Inversión | INVESTMENT | Intereses ganados, Servicios y renta |

| Concepto | Tipo | Rango de importes |
| --- | --- | --- |
| Ventas de mostrador | Ingreso | 300.00 a 4,000.00 |
| Servicios de consultoría | Ingreso | 2,000.00 a 15,000.00 |
| Intereses ganados | Ingreso | 50.00 a 600.00 |
| Nómina | Egreso | 16,500.00, fija los días 13 y 30 |
| Proveedores | Egreso | 500.00 a 9,000.00 |
| Servicios y renta | Egreso | 200.00 a 6,500.00 |

En Caja Chica, Tarjeta Corporativa e Inversión los egresos se generan al 30 %, 40 % y 5 % del rango, porque son gastos más chicos que los del banco.

### Reglas que el script comprueba antes de cargar

Si alguna falla, el script se detiene y no escribe nada.

| Regla de la actividad | Mínimo | Resultado |
| --- | ---: | ---: |
| Período principal | 30 días | 30 días |
| Cuentas activas | 4 | 4 |
| Conceptos distintos | 6 (3 + 3) | 6 (3 + 3) |
| Movimientos activos dentro del período | 40 | 58 |
| Días distintos con movimientos | 20 | 26 |
| Movimientos anteriores al período | 5 | 5 |
| Movimiento inactivo | 1 | 1 (Banco Operativo, 18 nov, 9,999.99, anulado) |
| Días sin movimientos | 3 | 4 (8, 15, 22 y 29 nov) |
| Cuenta sin movimientos en un subperíodo | 1 | Inversión, del 10 al 24 nov |
| Cuenta que termina en rojo | 1 | Tarjeta Corporativa |
| Saldo general final positivo | Sí | Sí |
| Más de un concepto por tipo | Sí | Sí |

### Resultados esperados

Los calcula el script desde la lista de movimientos, sin usar el servicio de balances. Se obtienen con `python scripts/preparar_demo.py --resumen`. La prueba `tests/test_graficas.py` (`ConjuntoDemoTest`) compara estos valores con lo que devuelve el API.

| Cuenta | Saldo inicial | Ingresos | Egresos | Saldo final |
| --- | ---: | ---: | ---: | ---: |
| Banco Operativo | 51,200.50 | 82,299.94 | 85,309.26 | 48,191.18 |
| Caja Chica | 1,800.00 | 23,401.98 | 8,456.04 | 16,745.94 |
| Tarjeta Corporativa | -1,500.00 | 0.00 | 11,986.36 | -13,486.36 |
| Inversión | 540.25 | 810.95 | 384.17 | 967.03 |
| **General (generalBalance)** | 52,040.75 | 106,512.87 | 106,135.83 | 52,417.79 |

| Fecha | Ingresos | Egresos | Net | Saldo acumulado |
| --- | ---: | ---: | ---: | ---: |
| 2026-11-01 | 2,042.17 | 316.82 | 1,725.35 | 53,766.10 |
| 2026-11-02 | 4,248.81 | 0.00 | 4,248.81 | 58,014.91 |
| 2026-11-03 | 710.24 | 5,601.28 | -4,891.04 | 53,123.87 |
| 2026-11-04 | 0.00 | 8,706.53 | -8,706.53 | 44,417.34 |
| 2026-11-05 | 3,081.02 | 0.00 | 3,081.02 | 47,498.36 |
| 2026-11-06 | 6,072.87 | 0.00 | 6,072.87 | 53,571.23 |
| 2026-11-07 | 289.86 | 1,688.94 | -1,399.08 | 52,172.15 |
| 2026-11-08 | 0.00 | 0.00 | 0.00 | 52,172.15 |
| 2026-11-09 | 0.00 | 591.35 | -591.35 | 51,580.80 |
| 2026-11-10 | 2,402.69 | 1,350.56 | 1,052.13 | 52,632.93 |
| 2026-11-11 | 1,680.14 | 4,545.70 | -2,865.56 | 49,767.37 |
| 2026-11-12 | 4,815.06 | 1,160.52 | 3,654.54 | 53,421.91 |
| 2026-11-13 | 2,564.93 | 18,155.79 | -15,590.86 | 37,831.05 |
| 2026-11-14 | 0.00 | 7,878.60 | -7,878.60 | 29,952.45 |
| 2026-11-15 | 0.00 | 0.00 | 0.00 | 29,952.45 |
| 2026-11-16 | 2,866.71 | 2,246.93 | 619.78 | 30,572.23 |
| 2026-11-17 | 2,546.11 | 7,893.52 | -5,347.41 | 25,224.82 |
| 2026-11-18 | 24,846.54 | 0.00 | 24,846.54 | 50,071.36 |
| 2026-11-19 | 8,836.32 | 426.88 | 8,409.44 | 58,480.80 |
| 2026-11-20 | 13,543.20 | 0.00 | 13,543.20 | 72,024.00 |
| 2026-11-21 | 2,950.94 | 0.00 | 2,950.94 | 74,974.94 |
| 2026-11-22 | 0.00 | 0.00 | 0.00 | 74,974.94 |
| 2026-11-23 | 6,796.31 | 10,707.88 | -3,911.57 | 71,063.37 |
| 2026-11-24 | 0.00 | 10,707.88 | -10,707.88 | 60,355.49 |
| 2026-11-25 | 0.00 | 955.53 | -955.53 | 59,399.96 |
| 2026-11-26 | 0.00 | 1,889.66 | -1,889.66 | 57,510.30 |
| 2026-11-27 | 5,905.92 | 314.40 | 5,591.52 | 63,101.82 |
| 2026-11-28 | 3,529.89 | 0.00 | 3,529.89 | 66,631.71 |
| 2026-11-29 | 0.00 | 0.00 | 0.00 | 66,631.71 |
| 2026-11-30 | 6,783.14 | 20,997.06 | -14,213.92 | 52,417.79 |

- **Cuenta que debe terminar en rojo:** Tarjeta Corporativa, con -13,486.36.
- **Resultado general esperado:** saldo inicial 52,040.75, ingresos 106,512.87, egresos 106,135.83, profit 377.04 y saldo final 52,417.79 (no está en rojo; 1 cuenta en rojo).

## 3. Comandos para cargar y restaurar

```bash
python scripts/preparar_balances.py --password Lab-Balances-1
python scripts/preparar_demo.py --password Lab-Balances-1
python scripts/preparar_demo.py --password Lab-Balances-1 --reiniciar
python scripts/preparar_demo.py --resumen
```

Qué hace cada uno:
1. `preparar_balances.py` carga los datos de control (G01 a G04). Si ya existen, no los duplica.
2. `preparar_demo.py` carga el conjunto de visualización y escribe `variables/graficas/`.
3. Con `--reiniciar` restaura el conjunto demo: borra la empresa demo (solo esa, por ejemplo después de G10) y la vuelve a crear igual.
4. Con `--resumen` solo imprime los resultados esperados, sin tocar la base.
