# Evidencias · Unidad III · Actividad 3 · Matriz de roles y permisos

**Datos:**
- **Empresa:** los datos de la actividad 7 (`scripts/preparar_balances.py`).
- **Personas:** las de esta actividad (`scripts/preparar_matriz.py`), todas en "Balances Empresa A":

| Usuario | Puesto | Para qué se usa |
| --- | --- | --- |
| `admin@balances-a.com` | ADMINISTRADOR | Edita la matriz y asigna puestos |
| `contador@balances-a.com` | CONTADOR | Ve la matriz sin poder guardarla (tiene `roles.read`, no `roles.write`) |
| `maria@balances-a.com` y `jose@balances-a.com` | CAPTURISTA | Comprueban el efecto de la columna Capturista |
| `pedro@balances-a.com` | CONSULTA → CAPTURISTA | Cambio de puesto |

Las capturas están en `unidad3_actividad3/capturas/`, y no muestran contraseñas ni tokens.

| # | Captura | Qué se ve | Regla que demuestra |
| --- | --- | --- | --- |
| 1 | `01-matriz-inicial.png` | La matriz con la sesión del administrador. Coincide celda por celda con la tabla 2.2: Administrador 10 de 10, Contador 8, Capturista 4 y Consulta 4. La columna Administrador está en solo lectura | La cuadrícula sale de `roles`, `permissions` y `rolePermissions`; «sí» es una relación activa |
| 2 | `02-graphiql-lista-capturista.png` *(se toma en GraphiQL)* | `ListaDelRol` con el `roleId` de Capturista: accounts.read, concepts.read, transactions.read y transactions.write | La columna de la pantalla es la misma que devuelve el API |
| 3 | `03-vista-previa.png` | En Capturista se marca "Crear cuentas". La vista previa dice: se activa accounts.write, se desactiva nada, 4 sin cambio, total final 5 | `previewRolePermissions` calcula el cambio sin escribir |
| 4 | `04-cuentas-capturista-antes.png` | María (Capturista) en Cuentas, **sin** "Nueva cuenta" | Sin accounts.write no se dibuja el alta |
| 5 | `05-cuentas-capturista-despues.png` | Después de guardar, María ve "Nueva cuenta" | Un cambio en la columna alcanza a todo el puesto |
| 6 | `06-cuentas-segundo-capturista.png` | José, el otro capturista, también ve "Nueva cuenta" sin que se editara su fila en Usuarios | La celda es el puesto, no la persona |
| 7 | `07-segundo-guardado-sin-cambios.png` | Guardar otra vez la misma columna: "sin cambios (changed: false)… no se duplicaron filas" | `setRolePermissions` es idempotente |
| 8 | `08-usuarios-cambio-de-puesto.png` | En Usuarios, Pedro pasa de Consulta a Capturista; "Administrador principal: no (sin cambios)" | `assignRole` deja un solo rol activo y no toca `isAdmin` |
| 9 | `09-matriz-consulta-sin-cambios.png` | La columna Consulta sigue igual (4 de 10) después del cambio de Pedro | Cambiar el puesto de una persona no mueve las celdas del rol que dejó |
| 10 | `10-contador-sin-guardar.png` | El contador ve la matriz con las casillas deshabilitadas y el aviso "puede ver la matriz, pero no cambiarla" | Con `roles.read` y sin `roles.write` no se guarda |
| 11 | `11-capturista-sin-roles.png` | El menú de María: Dashboard financiero, Cuentas y Conceptos; sin "Usuarios" ni "Roles y permisos" | El menú sigue la columna; sin `roles.read` no aparece la matriz |

**Comprobación adicional, en la prueba automática y en el recorrido:** con el token que Pedro tenía **antes** del cambio de puesto, `createTransaction` ya se guarda después de `assignRole`. El token no trae permisos: el servidor vuelve a leer `company_user_roles` en cada petición.

**Menú según la columna (sección 4.1):**

| Puesto | Menú que aparece |
| --- | --- |
| Administrador | Dashboard financiero, Usuarios, Cuentas, Conceptos, Roles y permisos |
| Contador | Dashboard financiero, Usuarios, Cuentas, Conceptos, Roles y permisos (solo lectura) |
| Capturista | Dashboard financiero, Cuentas, Conceptos |
| Consulta | Dashboard financiero, Usuarios, Cuentas, Conceptos |

**Pruebas automatizadas:**

```bash
python -m unittest discover -s tests -t . -v
```

Salen 31 pruebas `ok`. Las 6 de `tests/test_matriz.py` verifican:
- La matriz inicial.
- Que leerla exige token y `roles.read`.
- Que el contador no puede guardar.
- Que no se crean roles ni permisos sin `roles.write`.
- Que `assignRole` deja un rol activo sin tocar `isAdmin` ni la matriz.
- Que el administrador principal conserva su rol.
