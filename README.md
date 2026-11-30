# Sistema Financiero — API GraphQL

Actividad #3: gestión de empresas (día 1) y administración de usuarios asociados a cada empresa (día 2).

**Stack:** Python 3.11+, FastAPI, Strawberry GraphQL, SQLAlchemy, bcrypt y JWT.

## Instalación

```bash
python -m venv venv
source venv/Scripts/activate     # Linux o Mac: source venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

El editor GraphiQL queda disponible en <http://localhost:8000/graphql>.

Por defecto se usa SQLite, de modo que no hace falta levantar un servidor de base de datos. Para trabajar con PostgreSQL basta con cambiar `DATABASE_URL` en el archivo `.env`.

## Estructura

```
app/
├── main.py            FastAPI y montaje del router de GraphQL
├── config.py          variables de entorno
├── database.py        motor y sesiones de SQLAlchemy
├── models/            tablas companies, users y company_users
├── schemas/           tipos e inputs de GraphQL
├── graphql_api/       queries, mutations y contexto
├── services/          reglas de negocio
└── core/              hash de contraseñas, JWT, validadores y errores
```

Las reglas de negocio se concentran en `services/` en lugar de los resolvers, así pueden probarse sin levantar el servidor.

## Reglas de negocio

| ID | Regla |
| --- | --- |
| RN-01 | Cada empresa mantiene sus datos independientes de las demás |
| RN-02 | El correo electrónico es único en todo el sistema |
| RN-03 | Las contraseñas se almacenan como hash, nunca en texto plano |
| RN-04 | Cada empresa tiene un solo administrador principal |
| RN-05 | No se registran usuarios en empresas inexistentes o inactivas |
| RN-06 | La eliminación de una empresa es lógica, se conserva el registro |
| RN-07 | Un usuario no puede tener dos membresías en la misma empresa |
| RN-08 | Una cuenta inactiva no puede autenticarse |

## Operaciones

### Día 1: gestión de empresas

```graphql
# Crear empresa
mutation {
  createCompany(input: {
    name: "Alfa Financiera"
    legalName: "Alfa Financiera SA de CV"
    taxId: "AAA010101AAA"
    email: "contacto@alfa.com"
    phone: "9991234567"
  }) { id name isActive createdAt }
}

# Validación: nombre vacío
mutation { createCompany(input: { name: "  " }) { id } }

# Consultar empresas
query { companies(activeOnly: false) { id name taxId isActive } }
query { company(id: "PEGAR_ID") { name legalName taxId email phone isActive } }
query { company(id: "no-existe") { name } }

# Actualizar
mutation {
  updateCompany(input: { id: "PEGAR_ID", phone: "9997654321" }) {
    name legalName phone updatedAt
  }
}

# Eliminar (baja lógica)
mutation { deactivateCompany(id: "PEGAR_ID") { id name isActive } }
query { companies(activeOnly: true) { id name } }
```

### Día 2: usuarios y autenticación

```graphql
# Administrador principal
mutation {
  createCompanyAdmin(input: {
    companyId: "PEGAR_ID"
    name: "Ana López"
    email: "ana@alfa.com"
    password: "SuperSecreta1"
  }) { id isAdmin joinedAt user { id name email } company { name } }
}

# Usuario
mutation {
  createCompanyUser(input: {
    companyId: "PEGAR_ID"
    name: "Luis Pérez"
    email: "luis@alfa.com"
    password: "OtraClave99"
  }) { id isAdmin user { email } }
}

# Correo duplicado
mutation {
  createCompanyUser(input: {
    companyId: "PEGAR_ID", name: "Otro", email: "LUIS@alfa.com", password: "Clave12345"
  }) { id }
}

# Segundo administrador
mutation {
  createCompanyAdmin(input: {
    companyId: "PEGAR_ID", name: "Beto", email: "beto@alfa.com", password: "Clave12345"
  }) { id }
}

# Empresa inexistente
mutation {
  createCompanyUser(input: {
    companyId: "fantasma", name: "Nadie", email: "nadie@correo.com", password: "Clave12345"
  }) { id }
}

# Autenticación correcta e incorrecta
mutation {
  login(input: { email: "ana@alfa.com", password: "SuperSecreta1" }) {
    token tokenType user { id name email }
  }
}
mutation { login(input: { email: "ana@alfa.com", password: "equivocada" }) { token } }

# Usuarios de la empresa
query { companyUsers(companyId: "PEGAR_ID") { id isAdmin isActive user { name email } } }
```

La prueba de correo duplicado usa mayúsculas distintas de forma intencional: el correo se normaliza antes de compararse, de manera que `LUIS@alfa.com` y `luis@alfa.com` se reconocen como el mismo.

## Códigos de error

`VALIDATION_ERROR`, `COMPANY_NOT_FOUND`, `EMAIL_ALREADY_EXISTS`, `ADMIN_ALREADY_EXISTS`, `MEMBERSHIP_ALREADY_EXISTS`, `INVALID_CREDENTIALS`, `ACCOUNT_DISABLED` y `FORBIDDEN`.

Cada error viaja en `extensions.code` para que el cliente reaccione al código y no al texto del mensaje.

## Actividad 4 — Día 1: cuentas, conceptos y conceptos por cuenta

Todas las operaciones necesitan el id de una empresa activa. Si la base está vacía, primero hay que crear la empresa y copiar su id.

```graphql
# Cuentas (mínimo 3)
mutation { createAccount(input: { companyId: "ID_EMPRESA", accountType: DEBIT, name: "Cuenta Principal BBVA", bankName: "BBVA", accountNumber: "0123456789", clabe: "012180001234567890" }) { id name accountType isActive } }
mutation { createAccount(input: { companyId: "ID_EMPRESA", accountType: CASH, name: "Caja Chica", shortDescription: "Efectivo de oficina" }) { id name accountType } }
mutation { createAccount(input: { companyId: "ID_EMPRESA", accountType: CREDIT, name: "Tarjeta Corporativa", bankName: "Santander", cardLastDigits: "4417" }) { id name accountType } }

# Conceptos de ingreso (mínimo 5)
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: INCOME, name: "Ventas" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: INCOME, name: "Servicios" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: INCOME, name: "Intereses" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: INCOME, name: "Rendimientos" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: INCOME, name: "Otros ingresos" }) { id name conceptType } }

# Conceptos de egreso (mínimo 5)
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: EXPENSE, name: "Nómina" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: EXPENSE, name: "Renta" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: EXPENSE, name: "Servicios públicos" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: EXPENSE, name: "Proveedores" }) { id name conceptType } }
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: EXPENSE, name: "Impuestos" }) { id name conceptType } }

# Consultas
query { accounts(companyId: "ID_EMPRESA") { id name accountType bankName isActive } }
query { accounts(companyId: "ID_EMPRESA", accountType: DEBIT) { id name } }
query { concepts(companyId: "ID_EMPRESA", conceptType: INCOME) { id name } }
query { concepts(companyId: "ID_EMPRESA", conceptType: EXPENSE) { id name } }

# Asignar conceptos a una cuenta (mínimo 10 relaciones en total)
mutation { assignConceptToAccount(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO" }) { id isActive account { name } concept { name conceptType } } }

# Conceptos asociados a una cuenta
query { accountConcepts(accountId: "ID_CUENTA") { id isActive concept { id name conceptType } } }

# Desactivar la relación
mutation { removeConceptFromAccount(accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO") }
```

### Casos que deben fallar

```graphql
# DUPLICATE_ACCOUNT: nombre de cuenta repetido en la misma empresa
mutation { createAccount(input: { companyId: "ID_EMPRESA", accountType: CASH, name: "Caja Chica" }) { id } }

# DUPLICATE_CONCEPT: nombre de concepto repetido en la misma empresa
mutation { createConcept(input: { companyId: "ID_EMPRESA", conceptType: INCOME, name: "Ventas" }) { id } }

# RELATION_ALREADY_EXISTS: el concepto ya está asignado a esa cuenta
mutation { assignConceptToAccount(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO" }) { id } }

# COMPANY_MISMATCH: cuenta y concepto de empresas distintas
mutation { assignConceptToAccount(input: { accountId: "ID_CUENTA_OTRA_EMPRESA", conceptId: "ID_CONCEPTO" }) { id } }

# RELATION_NOT_FOUND: quitar una relación que no existe
mutation { removeConceptFromAccount(accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_NO_ASIGNADO") }
```

## Actividad 4 — Día 2: movimientos financieros

`createTransaction` exige usuario autenticado. Primero hay que obtener el token y colocarlo en el panel de Headers de GraphiQL:

```graphql
mutation { login(input: { email: "ana@alfa.com", password: "SuperSecreta1" }) { token } }
```

```json
{ "Authorization": "Bearer PEGAR_EL_TOKEN" }
```

```graphql
# Ingreso
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_INCOME", transactionType: INCOME, amount: "12500.50", shortDescription: "Venta de septiembre" }) { id amount transactionType transactionDate capturedAt account { name } concept { name conceptType } capturedByUser { name email } } }

# Egreso
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_EXPENSE", transactionType: EXPENSE, amount: "8400.00", shortDescription: "Pago de nómina" }) { id amount transactionType capturedByUser { name email } } }

# Consultas
query { transactions(limit: 50) { id transactionType amount transactionDate account { name } concept { name } capturedByUser { email } } }
query { transactions(accountId: "ID_CUENTA", limit: 20) { id transactionType amount } }
query { transactions(transactionType: EXPENSE, limit: 20) { id amount concept { name } } }
query { transactions(limit: 5, offset: 5) { id amount } }

# Eliminar
mutation { deleteTransaction(id: "ID_MOVIMIENTO") { id isActive } }
```

### Casos que deben fallar

```graphql
# INVALID_AMOUNT
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_INCOME", transactionType: INCOME, amount: "0" }) { id } }

# ACCOUNT_NOT_FOUND
mutation { createTransaction(input: { accountId: "fantasma", conceptId: "ID_CONCEPTO_INCOME", transactionType: INCOME, amount: "100" }) { id } }

# CONCEPT_NOT_FOUND
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "fantasma", transactionType: INCOME, amount: "100" }) { id } }

# CONCEPT_NOT_ALLOWED: el concepto no está asignado a esa cuenta
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_NO_ASIGNADO", transactionType: EXPENSE, amount: "100" }) { id } }

# UNAUTHENTICATED: la misma mutation sin el encabezado Authorization
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_INCOME", transactionType: INCOME, amount: "100" }) { id } }

# TRANSACTION_TYPE_MISMATCH: concepto de ingreso registrado como egreso
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_INCOME", transactionType: EXPENSE, amount: "100" }) { id } }

# COMPANY_MISMATCH: token de un usuario de otra empresa
mutation { createTransaction(input: { accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO_INCOME", transactionType: INCOME, amount: "100" }) { id } }
```

## Códigos de error de la actividad 4

`DUPLICATE_ACCOUNT`, `DUPLICATE_CONCEPT`, `RELATION_ALREADY_EXISTS`, `RELATION_NOT_FOUND`, `ACCOUNT_NOT_FOUND`, `CONCEPT_NOT_FOUND`, `CONCEPT_NOT_ALLOWED`, `COMPANY_MISMATCH`, `INVALID_AMOUNT`, `TRANSACTION_TYPE_MISMATCH`, `TRANSACTION_NOT_FOUND` y `UNAUTHENTICATED`.

## Regla financiera

Todos los montos se almacenan como positivos y el tipo de movimiento determina su efecto: `INCOME` suma y `EXPENSE` resta. El balance de una cuenta es la suma de sus ingresos menos la suma de sus egresos.

## Unidad II · Actividad 3: roles y permisos

Seguridad basada en roles (RBAC) en su variante plana. Un usuario no recibe permisos sueltos: su membresía (`CompanyUser`) recibe **un rol activo**, y ese rol trae su lista de permisos.

```
Role        N ──── role_permissions ──── N   Permission
CompanyUser 1 ──── company_user_roles ─── N   Role   (un solo rol activo por membresía)
```

Tablas nuevas: `roles`, `permissions`, `role_permissions` y `company_user_roles`. Se crean con `create_all` al arrancar y no tocan las tablas que ya existen.

Al arrancar, `seed_access_catalog` hace lo siguiente sin duplicar nada:

- Inserta los 4 roles si la tabla `roles` está vacía.
- Inserta los 10 permisos si la tabla `permissions` está vacía.
- Carga la matriz para cada rol que todavía no tenga permisos.
- Les da rol a las membresías anteriores: `ADMINISTRADOR` si son `isAdmin` y `CONSULTA` en otro caso.

| Permiso | ADMINISTRADOR | CONTADOR | CAPTURISTA | CONSULTA |
| --- | --- | --- | --- | --- |
| company.users.read | sí | sí | no | sí |
| company.users.write | sí | no | no | no |
| accounts.read | sí | sí | sí | sí |
| accounts.write | sí | sí | no | no |
| concepts.read | sí | sí | sí | sí |
| concepts.write | sí | sí | no | no |
| transactions.read | sí | sí | sí | sí |
| transactions.write | sí | sí | sí | no |
| roles.read | sí | sí | no | no |
| roles.write | sí | no | no | no |

`createCompanyAdmin` sigue dejando `isAdmin = true`, y la regla de un solo administrador no cambia. Además, esa membresía recibe el rol `ADMINISTRADOR`. `createCompanyUser` crea la membresía con el rol `CONSULTA`, y el administrador lo cambia después con `assignRole`.

### El permiso se exige antes de escribir

`exigir_permiso(db, company_user_id, codigo)`, en `app/services/role_service.py`, sigue esta cadena: membresía activa → rol activo → permisos activos del rol → ¿está el código? Si falta, lanza `PERMISSION_DENIED` antes de cualquier `commit`, así que no queda ninguna fila a medias. Si la membresía es de otra empresa, la operación responde `COMPANY_MISMATCH`.

| Operación | Permiso |
| --- | --- |
| createCompanyUser, deactivateCompanyUser | company.users.write |
| createAccount | accounts.write |
| createConcept, assignConceptToAccount, removeConceptFromAccount | concepts.write |
| createTransaction, deleteTransaction | transactions.write |
| assignRole, assignPermissionToRole, removePermissionFromRole | roles.write |
| accounts, concepts, transactions (consultas) | `.read` correspondiente |

Todas reciben `actorCompanyUserId`, que es la membresía con la que se prueba. `createTransaction` además sigue pidiendo el token, y la membresía indicada tiene que ser del usuario autenticado.

### Consultas para la comprobación

```graphql
# Catálogos
query { roles { id code name isActive } }
query { permissions { id code name } }
query { rolePermissions(roleId: "ID_CAPTURISTA") { permission { code } } }
query { rolePermissions(roleId: "ID_CONSULTA") { permission { code } } }

# Administrador (recibe ADMINISTRADOR) y usuarios con su rol
mutation { createCompanyAdmin(input: { companyId: "ID_EMPRESA", name: "Ana", email: "ana@alfa.com", password: "Clave12345" }) { id isAdmin role { code } } }
mutation { createCompanyUser(input: { actorCompanyUserId: "ID_MEMBRESIA_ADMIN", companyId: "ID_EMPRESA", name: "Luis", email: "luis@alfa.com", password: "Clave12345" }) { id role { code } } }
mutation { assignRole(input: { actorCompanyUserId: "ID_MEMBRESIA_ADMIN", companyUserId: "ID_MEMBRESIA_LUIS", roleId: "ID_CAPTURISTA" }) { id isActive role { code } companyUser { user { email } } } }
query { companyUsers(companyId: "ID_EMPRESA") { id isAdmin role { code } user { email } } }

# createAccount: aceptado para el contador, rechazado para el capturista
mutation { createAccount(input: { actorCompanyUserId: "ID_MEMBRESIA_CONTADOR", companyId: "ID_EMPRESA", accountType: CASH, name: "Caja Chica" }) { id name } }
mutation { createAccount(input: { actorCompanyUserId: "ID_MEMBRESIA_CAPTURISTA", companyId: "ID_EMPRESA", accountType: CASH, name: "Caja 2" }) { id } }

# createTransaction (con el token del mismo usuario en Headers)
mutation { createTransaction(input: { actorCompanyUserId: "ID_MEMBRESIA_CAPTURISTA", accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO", transactionType: INCOME, amount: "100" }) { id amount capturedByUser { email } } }
mutation { createTransaction(input: { actorCompanyUserId: "ID_MEMBRESIA_CONSULTA", accountId: "ID_CUENTA", conceptId: "ID_CONCEPTO", transactionType: INCOME, amount: "100" }) { id } }

# Consultas protegidas
query { transactions(actorCompanyUserId: "ID_MEMBRESIA", limit: 20) { id amount } }
query { accounts(companyId: "ID_EMPRESA", actorCompanyUserId: "ID_MEMBRESIA") { id name } }

# Configuración de la matriz
mutation { assignPermissionToRole(input: { actorCompanyUserId: "ID_MEMBRESIA_ADMIN", roleId: "ID_ROL", permissionId: "ID_PERMISO" }) { id isActive role { code } permission { code } } }
mutation { removePermissionFromRole(actorCompanyUserId: "ID_MEMBRESIA_ADMIN", roleId: "ID_ROL", permissionId: "ID_PERMISO") }
mutation { createRole(input: { code: "AUDITOR", name: "Auditor" }) { id code } }
mutation { deactivateRole(id: "ID_ROL") { id isActive } }
mutation { createPermission(input: { code: "reports.read", name: "Ver reportes" }) { id code } }
```

```sql
SELECT code, name FROM roles;
SELECT code FROM permissions;
SELECT r.code, p.code FROM role_permissions rp
  JOIN roles r ON r.id = rp.role_id JOIN permissions p ON p.id = rp.permission_id
  WHERE rp.is_active = 1 ORDER BY r.code, p.code;
```

Códigos de error nuevos: `PERMISSION_DENIED`, `MEMBERSHIP_NOT_FOUND`, `ROLE_NOT_FOUND`, `PERMISSION_NOT_FOUND`, `DUPLICATE_ROLE`, `DUPLICATE_PERMISSION`, `ROLE_PERMISSION_ALREADY_EXISTS` y `ROLE_PERMISSION_NOT_FOUND`.

## Unidad II · Actividad 5: configurar permisos con GraphQL

### Integrantes y aportaciones

| Integrante | Aportación |
| --- | --- |
| _(nombre)_ | _(qué hizo)_ |
| _(nombre)_ | _(qué hizo)_ |

### Qué se agregó

Tres funcionalidades sobre la tabla `role_permissions`, todas en `app/services/role_service.py`:

| Operación | Tipo | Permiso que exige | Qué hace |
| --- | --- | --- | --- |
| `permissionCatalog(resource)` | query | roles.read | Permisos activos, filtrados por recurso con el enum `PermissionResource` |
| `previewRolePermissions(input)` | query | roles.read | Valida la lista propuesta y calcula qué se activa, se desactiva y no cambia. No escribe |
| `setRolePermissions(input)` | mutation | roles.write | Deja exactamente la lista recibida, con un solo `commit` |

- **Cálculo compartido:** la previsualización y la aplicación usan las mismas funciones `_validate_proposal` y `_compute_plan`.
- **Atomicidad:** `_apply_plan` hace `flush` sin confirmar. `set_role_permissions` confirma una sola vez, y si algo falla hace `rollback`.
- **Idempotencia:** repetir la misma lista devuelve `changed: false` y no escribe nada.
- **Reactivación:** una pareja que estuvo inactiva se reactiva en la misma fila, así que conserva su id. La restricción `uq_role_permission` (role_id, permission_id) evita duplicados.
- **Validaciones:**
  - El rol debe existir y estar activo, y no puede ser `ADMINISTRADOR` (regla de este laboratorio).
  - Cada permiso debe existir y estar activo.
  - No se aceptan ids repetidos: `"abc"` y `"ABC"` cuentan como el mismo UUID.
  - La lista vacía `[]` es válida y desactiva todas las relaciones del rol.
- **Carga inicial:** solo carga la matriz en un rol que **nunca** tuvo filas. Un rol con todas sus filas inactivas es una lista vacía decidida a propósito y no se repone al reiniciar.

No se modificó la estructura de ninguna tabla, así que no hace falta migración: la restricción de unicidad ya existía desde la actividad 3.

### Dependencias e inicio

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

GraphiQL queda en <http://localhost:8000/graphql>. La base es SQLite (`financial.db`), y las consultas de verificación están en `comprobaciones.sql`.

### Preparar los datos

1. Crea la empresa y a Ana con `createCompany` y `createCompanyAdmin`, como en la actividad 3.
2. Obtén los id reales con las operaciones `ConsultarRoles` y `ConsultarPermisos`.
3. Haz `login` con Ana y pon su token en **Headers** (ver actividad 6). Los id de roles y permisos de `variables/*.json` son los de nuestra base. Si la base se vuelve a crear, cambian y hay que actualizarlos.

### Operaciones y variables

Las operaciones están en `operaciones.graphql`. En GraphiQL se pega el archivo completo, se pone el JSON en **Variables** y se elige la operación con el botón ▶.

| Operación | Archivo de variables | Caso |
| --- | --- | --- |
| `ConsultarRoles`, `ConsultarPermisos` | ninguno | E01 |
| `ListaDeCapturista` | `variables/capturista.json` (solo `roleId`) | E01 |
| `ExplorarCatalogo` (alias + fragmento) | ninguno | E02 |
| `CatalogoCompleto` | ninguno | E02 |
| `CatalogoRecursoInexistente` (en `operaciones_error_e02.graphql`) | ninguno | E02 |
| `RevisarConfiguracion` | `variables/s1_capturista.json` | E03 |
| `AplicarConfiguracion` | `variables/s1_capturista.json` (dos veces) | E04 |
| `AplicarConfiguracion` | `variables/s0_capturista.json` y luego `s1_capturista.json` | E05 |
| `RevisarConfiguracion` y `AplicarConfiguracion` | `variables/e06_*.json` | E06 |
| `AplicarConfiguracion` | `variables/vacia_capturista.json` | E08 |
| `AplicarConfiguracion` | `variables/s0_capturista.json` | E09 |
| `ConsultarCuentas`, `RegistrarMovimiento` | `variables/e10_*.json` | E10 |

`CatalogoRecursoInexistente` va en un archivo aparte porque GraphQL valida el documento completo, y un error de validación impediría ejecutar las demás operaciones.

Los casos de E06 que requieren un rol o un permiso inactivo se preparan y se restauran con las sentencias de la sección 6 de `comprobaciones.sql`.

### Prueba E07 (reversión)

```bash
python -m unittest tests.test_e07_rollback -v
```

La prueba usa una base temporal, así que no toca `financial.db`. Reemplaza el `commit` de la sesión por uno que falla justo después del `flush`. Comprueba que en ese punto los cambios ya estaban escritos sin confirmar, y luego verifica desde una sesión nueva que la configuración quedó igual que antes.

### Archivos de la entrega

`investigacion.md`, `operaciones.graphql`, `operaciones_error_e02.graphql`, `variables/`, `configuracion_inicial.json`, `configuracion_final.json`, `comprobaciones.sql`, `evidencias.md`, `evidencias/` y `tests/`.

## Unidad II · Actividad 6: control de acceso según el rol

El cliente ya no elige quién es. `login` comprueba el hash de la contraseña y, si coincide, el servidor firma un **JWT** (HS256, 30 minutos). Cada ruta protegida lee la membresía de ese token y luego aplica `exigir_permiso`, con el mismo permiso de antes. El argumento `actorCompanyUserId` **ya no existe** en ninguna operación.

> Los ejemplos de las actividades 3 y 4 de este README que todavía muestran `actorCompanyUserId` son históricos. Hoy esas operaciones se llaman **sin** ese argumento y con el token en el encabezado.

### El secreto (JWT_SECRET)

El secreto no está en el código ni en Git: se lee de la variable de ambiente `JWT_SECRET`, o del archivo `.env`, que está en `.gitignore`. Para configurarlo, una sola vez:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
# pega el resultado en .env:  JWT_SECRET=<el texto de 64 caracteres>
python -m pip install -r requirements.txt   # instala PyJWT
python -m uvicorn app.main:app --reload
```

Si falta `JWT_SECRET`, el servidor no arranca y explica cómo generarlo. `.env.example` trae la variable documentada, sin un valor real.

### Qué lleva el token

| Dato | Para qué |
| --- | --- |
| `companyUserId` | La membresía con la que entró la persona |
| `companyId` | La empresa de esa membresía; la copia el servidor desde la fila, el cliente no la elige |
| `exp` | Vencimiento (30 minutos) |

No lleva la contraseña, el hash ni los permisos. El rol se lee en MySQL/SQLite en **cada** petición, así que un `assignRole` se nota en la siguiente petición con el mismo token. Si una persona pertenece a varias empresas, envía `companyId` en `login` y obtiene un token por empresa.

Para ver los datos legibles de un token, sin la firma:
```bash
python -c "import jwt,sys; print(jwt.decode(sys.argv[1], options={'verify_signature': False}))" PEGAR_TOKEN
```

### Cómo se valida en cada ruta

`leer_actor`, en `app/graphql_api/auth.py`, hace estas comprobaciones en orden. Cualquier falla responde `UNAUTHENTICATED` y no escribe nada:

1. ¿Viene `Authorization: Bearer ...` y la firma es válida? Solo se acepta HS256.
2. ¿`exp` todavía no pasó?
3. ¿La membresía existe, está activa y es de la empresa del token?

Después, `exigir_permiso` revisa el rol activo, igual que antes (`PERMISSION_DENIED`). Si el recurso pertenece a otra empresa, responde `COMPANY_MISMATCH`.

| Ruta | Permiso |
| --- | --- |
| createCompanyUser, deactivateCompanyUser | company.users.write |
| accounts, createAccount | accounts.read, accounts.write |
| concepts, createConcept, assignConceptToAccount, removeConceptFromAccount | concepts.read, concepts.write |
| transactions, createTransaction, deleteTransaction | transactions.read, transactions.write |
| permissionCatalog, previewRolePermissions | roles.read |
| setRolePermissions, assignRole, assignPermissionToRole, removePermissionFromRole | roles.write |

`login`, `createCompany` y `createCompanyAdmin` no piden token.

### Uso en GraphiQL

1. Ejecuta `mutation { login(input: { email: "...", password: "..." }) { tokenType token user { name } } }`.
2. En el panel **Headers** escribe `{ "Authorization": "Bearer TOKEN_QUE_DEVOLVIO_LOGIN" }`.
3. Ejecuta las demás operaciones sin `actorCompanyUserId`.

No pegues tokens vigentes en capturas, chats ni en el repositorio.

Para probar un token vencido, genera uno ya caducado en la máquina del servidor (usa el mismo `JWT_SECRET` del `.env`):
```bash
python -c "from app.core.security import crear_token; print(crear_token('ID_MEMBRESIA', 'ID_EMPRESA', minutos=-1))"
```

## Unidad II · Actividad 7: balances por cuenta y balance general

### Integrantes

Carlos Alfonso, Euruviel Márquez, Michelle Cámara y Gael Magaña.

### Qué se agregó

- **`app/services/balance_service.py`:** calcula los balances. Hace una sola consulta agregada (`SUM` con `CASE`) que parte de las cuentas con un `LEFT JOIN` a los movimientos activos, agrupa por cuenta y ordena por id. El balance general suma el mismo detalle; no hace una consulta por cada cuenta.
- **Consultas `accountBalance(accountId, fromDate, toDate)` y `generalBalance(fromDate, toDate)`:** con los tipos `AccountBalance` y `GeneralBalance`. Exigen el token y los permisos `accounts.read` y `transactions.read`, y toman la empresa de la sesión. No reciben `companyId`.
- **`createTransaction`:** acepta `transactionDate` (DateTime con zona), lo convierte a UTC y lo guarda. Si se omite, usa el instante actual. `capturedAt` siempre lo asigna el servidor.
- **Montos:** deben ser positivos, finitos y con máximo 2 decimales. Se rechaza la precisión extra en lugar de redondearla.

**Reglas del cálculo**, todas con `Decimal` y dos decimales:
- El saldo inicial son los movimientos con `transaction_date` antes de `fromDate 00:00 UTC`.
- El período va de `fromDate 00:00` (incluido) a `toDate + 1 día 00:00` (excluido).
- `profit = ingresos − egresos` y `saldo final = saldo inicial + profit`.
- `isInRed = saldo final < 0`.
- Solo cuentan los movimientos activos. Las cuentas desactivadas siguen apareciendo con `isActive: false`.
- Todo está en MXN. Las fechas se guardan en UTC sin zona y se devuelven marcadas como UTC.

No hay tabla ni columna de balances: consultar no escribe nada. No se agregaron columnas ni índices, así que no hay migración.

### Preparar los datos de prueba

Con el `.env` de la actividad 6 configurado:

```bash
python scripts/preparar_balances.py --password UNA_CLAVE_DE_LABORATORIO
```

El script crea, una sola vez, cinco empresas de prueba (A de referencia, B, Sin Cuentas, Pruebas y Rojos) con sus usuarios, cuentas, conceptos y movimientos. Después escribe en `variables/balances/` los JSON con los id reales. Si se vuelve a correr, no duplica nada. La contraseña no se guarda en ningún archivo.

La preparación y restauración de B07 y B08, y las consultas de verificación, están en `comprobaciones_balances.sql`.

### Consultar en GraphiQL

1. Haz `login` con el usuario de la empresa del caso (por ejemplo `admin@balances-a.com`) y pon el token en Headers.
2. Pega `operaciones.graphql` y ejecuta `BalanceDeUnaCuenta` o `BalanceDeLaEmpresa` con el JSON correspondiente de `variables/balances/`.

| Operación | Variables | Casos |
| --- | --- | --- |
| `BalanceDeUnaCuenta` | `cuenta_banco.json`, `cuenta_caja.json`, `cuenta_ahorro.json`, `b02_banco_dia_28.json`, `b04_limites.json`, `b05_fechas.json`, `b06_centavos.json`, `b07_anulable.json`, `b08_cuenta.json`, `b12_cuenta_ajena.json`, `b15_egreso.json` | B01, B02, B04 a B08, B12, B15 |
| `BalanceDeLaEmpresa` | `periodo.json`, `b10_fechas_invertidas.json`, `b10_fecha_inexistente.json` | B01, B03, B08 a B15 |
| `RegistrarMovimientoConFecha` | `b05_registrar.json`, `b13_registrar.json`, `b15_registrar.json` | B05, B13, B15 |
| `AnularMovimiento` | `b07_anular.json` | B07 |
| `AsignarOtroConcepto` | `b09_concepto.json` | B09 |
| `RetirarLecturaDeMovimientos` y `RestaurarLecturaDeMovimientos` | `b14_permiso.json` | B14 |

### Pruebas automatizadas

```bash
python -m unittest discover -s tests -t . -v
```

`tests/test_balances.py` prueba B01, B02, B04, B06 y B12 contra una base temporal (no toca `financial.db`), con los resultados esperados escritos a mano. `tests/test_e07_rollback.py` es la prueba de la actividad 5.

Las evidencias de B01 a B15 están en `actividad7/evidencias.md`. La explicación de saldo inicial, profit, saldo final y números rojos con los números de Banco y Caja está en `actividad7/explicacion.md`.

## Unidad III · Actividad 1: dashboard financiero

### Integrantes

Carlos Alfonso, Euruviel Márquez, Michelle Cámara y Gael Magaña.

### Qué se eligió

Una **página web sencilla (HTML + CSS + JavaScript, sin dependencias)** en la carpeta `dashboard/`. La sirve el mismo servidor FastAPI en **`/dashboard/`**, así que el dashboard y el API comparten origen: no hace falta CORS ni instalar Node.

- **Datos:** los números salen de la consulta `generalBalance`. El cliente no recalcula nada; solo da formato al texto que envía el servidor (MXN, dos decimales).
- **Sesión:** el token de `login` se guarda en `sessionStorage` y viaja en `Authorization: Bearer`. Al cerrar sesión, o si el token falla, se borra y se regresa al login.
- **Empresa:** sale del token. El cliente no envía `companyId` para elegir otra empresa ni `actorCompanyUserId`.
- **Diseño:** barra lateral, tarjeta principal con el saldo final, tarjetas de saldo inicial, ingresos, egresos y profit, bloque de riesgo con anillo, y tabla por cuenta. Las dos gráficas (opcionales) dibujan los mismos datos de `generalBalance.accounts` en SVG, sin librerías. Convierten los importes a número solo para el largo de las barras; los montos que se leen son el texto del servidor.

### Cómo levantarlo

```bash
python -m pip install -r requirements.txt
cp .env.example .env            # y poner JWT_SECRET (ver actividad 6)
python scripts/preparar_balances.py --password UNA_CLAVE_DE_LABORATORIO   # una sola vez
python -m uvicorn app.main:app --reload
```

| Qué | Dirección |
| --- | --- |
| Dashboard | <http://localhost:8000/dashboard/> |
| GraphiQL | <http://localhost:8000/graphql> |

La base es SQLite (`financial.db`). No hace falta levantar MySQL ni Docker para la demo.

Si algún día el dashboard se sirve desde otro origen (por ejemplo `http://localhost:5173`), se cambia `API_URL` en `dashboard/app.js` y se agrega `CORS_ORIGINS=http://localhost:5173` al `.env`.

### Usuario y período de demostración

| Usuario | Contraseña | Para qué |
| --- | --- | --- |
| `admin@balances-a.com` | la que se usó en `preparar_balances.py` | Demo principal (Banco / Caja / Ahorro) |
| `consulta@balances-a.com` | la misma | Rol CONSULTA (lee balances); sirve para el caso "sin permiso" |
| `admin@balances-vacia.com` | la misma | Empresa sin cuentas (estado vacío) |

**Período:** del 26 al 30 de octubre de 2026. Es el que trae el dashboard por defecto. Los valores esperados son saldo inicial $1,000.00, ingresos $3,500.00, egresos $2,900.00, profit $600.00, saldo final $1,600.00, general sin números rojos y 1 cuenta en rojo (Caja).

### Archivos de la entrega

| Archivo | Contenido |
| --- | --- |
| `dashboard/` | Código del cliente: `index.html`, `styles.css` y `app.js` |
| `unidad3_actividad1/boceto.png` y `boceto.svg` | Boceto con los 5 bloques: encabezado, controles, indicadores, riesgo y detalle |
| `unidad3_actividad1/evidencias.md` | Capturas y resultados |
| `unidad3_actividad1/guion_demo.md` | Guion de la demostración del final del parcial |
| `tests/test_dashboard.py` | Pruebas de que el dashboard se sirve y consume `generalBalance` |

## Unidad III · Actividad 2: dashboard administrativo e idempotencia

### Parte 1 · `createTransaction` idempotente

**Qué cambió:**
- **Llave:** `CreateTransactionInput` acepta `idempotencyKey`, opcional. El cliente genera una llave por acción, por ejemplo un UUID al pulsar Guardar, y la repite si reintenta.
- **Tabla nueva `idempotency_keys`:** guarda la empresa, la operación, la llave, el hash SHA-256 del cuerpo y el id del movimiento, con índice único `(company_id, operation, key)`.

**Cómo se procesa una petición:**
1. Si la llave ya existe con los mismos datos, se devuelve el movimiento guardado y no se inserta otra fila.
2. Si existe con otros datos, responde `IDEMPOTENCY_KEY_REUSED`.
3. Si no existe, el movimiento y la llave se guardan en la **misma transacción** (un solo `COMMIT`).
4. Si dos peticiones con la misma llave llegan al mismo tiempo, el índice único rechaza la segunda, y esa petición devuelve el movimiento de la primera.

Sin llave, cada envío sigue siendo un movimiento nuevo, como antes.

**Cómo se prueba:**
- **Variables:** vuelve a correr `python scripts/preparar_balances.py --password CLAVE`. No duplica datos; solo escribe `variables/balances/idempotencia_llave_1.json` y `idempotencia_llave_2.json`.
- **GraphiQL:** ejecuta la operación `MovimientoIdempotente` de `operaciones.graphql`, con el token de `admin@balances-a.com`.
- **Base:** la verificación está en la sección 10 de `comprobaciones_balances.sql`.

### Parte 2 · Dashboard administrativo

**Cómo se entra:** es la misma aplicación y el mismo inicio de sesión de la actividad 1, en <http://localhost:8000/dashboard/>. El menú lateral separa **Finanzas** (dashboard financiero) de **Administración** (Usuarios, Cuentas y Conceptos). Cada sección tiene su propia dirección: `#/usuarios`, `#/cuentas` y `#/conceptos`. "Cerrar sesión" borra el token y regresa al login.

| Sección | Lee | Escribe (solo si el rol tiene el permiso) |
| --- | --- | --- |
| Usuarios | `companyUsers` (`company.users.read`) | `createCompanyUser` y `deactivateCompanyUser` (`company.users.write`) |
| Cuentas | `accounts` (`accounts.read`) | `createAccount` (`accounts.write`) |
| Conceptos | `concepts` y `accountConcepts` (`concepts.read`) | `createConcept`, `assignConceptToAccount` y `removeConceptFromAccount` (`concepts.write`) |

**Reglas del dashboard:**
- **Botones:** la consulta nueva `myPermissions` devuelve los permisos del rol de la sesión. Con ella el dashboard decide qué botones dibuja; el servidor vuelve a exigir cada permiso.
- **Seguridad:** `companyUsers` y `accountConcepts` ahora piden token y solo devuelven datos de la empresa de la sesión. La contraseña no es un campo consultable.
- **Bajas:** son lógicas (`isActive = false`). No se puede desactivar al administrador principal ni la propia membresía.
- **Después de cada alta:** la tabla se vuelve a consultar. Los errores del API, como correo duplicado o concepto ya asignado, se muestran en la pantalla.

**Rol usado para probar la escritura:** ADMINISTRADOR (`admin@balances-a.com`). Para comprobar que sin permiso de escritura no aparecen las altas, se usó CONSULTA (`consulta@balances-a.com`).

**Evidencias:** en `unidad3_actividad2/evidencias.md`, con las capturas en `unidad3_actividad2/capturas/`.

## Unidad III · Actividad 3: matriz de roles y permisos

**Cómo se abre:** en <http://localhost:8000/dashboard/>, menú **Administración → Roles y permisos** (`#/roles`). El ítem solo aparece si el rol de la sesión tiene `roles.read`. El menú completo se dibuja según los permisos de la sesión: por ejemplo, el Capturista no ve Usuarios ni Roles y permisos.

**Qué hace la pantalla:**
- **La cuadrícula:** 4 columnas (Administrador, Contador, Capturista y Consulta) y 10 filas agrupadas en Usuarios, Cuentas, Conceptos, Movimientos y Roles. Sale de `roles`, `permissions` y `rolePermissions`: «Sí» es una relación activa y «No» es la ausencia de concesión.
- **Columna Administrador:** se ve y no se edita.
- **Editar:** solo con `roles.write`, en las columnas Contador, Capturista y Consulta. Cada columna tiene **Vista previa y guardar**:
  1. `previewRolePermissions` muestra qué se activa, qué se desactiva, cuántos quedan sin cambio y el total final.
  2. **Guardar columna** llama a `setRolePermissions` con la lista completa.
  3. La columna se vuelve a leer del servidor. Guardar otra vez sin cambios muestra `changed: false`.
- **El puesto de cada persona:** en **Usuarios**, la columna Rol tiene un selector que llama a `assignRole` (solo con `roles.write`). Deja un solo rol activo y no cambia `isAdmin`. El administrador principal conserva el rol Administrador, y nadie cambia su propio puesto desde ahí.

**Backend:**
- `roles`, `role`, `permissions` y `rolePermissions` ahora exigen el token y `roles.read`.
- `createRole`, `deactivateRole` y `createPermission` exigen `roles.write`.
- `assignRole` no deja quitarle el rol ADMINISTRADOR al administrador principal.

**Usuarios para probar** (después de `python scripts/preparar_balances.py --password CLAVE`, corre `python scripts/preparar_matriz.py --password CLAVE`):

| Usuario | Puesto | Para qué |
| --- | --- | --- |
| `admin@balances-a.com` | ADMINISTRADOR | Edita la matriz y asigna puestos |
| `contador@balances-a.com` | CONTADOR | Ve la matriz sin poder guardarla |
| `maria@balances-a.com` y `jose@balances-a.com` | CAPTURISTA | Comprueban el efecto de un cambio en la columna Capturista (aparece "Nueva cuenta") |
| `pedro@balances-a.com` | CONSULTA | Se le cambia el puesto a Capturista en Usuarios |

**Evidencias:** en `unidad3_actividad3/evidencias.md`, con las capturas en `unidad3_actividad3/capturas/`.

## Unidad III · Actividad 4: visualización gráfica de información financiera

**Cómo se abre:** en <http://localhost:8000/dashboard/>, menú **Gráficas**, con dos vistas:
- **Por cuenta** (`#/graficas-cuenta`).
- **Empresa** (`#/graficas-empresa`).

Las dos usan el mismo período de la barra de contexto que el dashboard financiero: un solo formulario (fechas y Actualizar) alimenta indicadores, tablas y gráficas. El menú **Períodos rápidos** pone los períodos de prueba (Control: 26 oct – 30 oct 2026; Demo: 1 nov – 30 nov 2026).

**Herramienta de visualización:** Chart.js 4.4.7 (licencia MIT), copiado en `dashboard/vendor/chart.umd.min.js` para que funcione sin internet. Chart.js solo dibuja: los puntos los calcula el backend.

**Flujo:**

```
Dashboard (dashboard/graficas.js)
  → GraphQL / Strawberry con Bearer token (accountFinancialSeries, companyFinancialSeries, generalBalance)
    → reglas, permisos y balances (app/services/balance_service.py)
      → SQLAlchemy (GROUP BY por día)
        → base de datos
```

**Backend (contrato de la actividad):**
- `accountFinancialSeries(accountId, fromDate, toDate)` y `companyFinancialSeries(fromDate, toDate)` devuelven `points { date totalIncome totalExpense net balance }`.
- Cada día del período aparece una vez y en orden ascendente, aunque valga 0.00.
- El primer saldo parte de `openingBalance` y cada punto suma el `net` del día, así que el último coincide con `closingBalance`.
- Todo se calcula con `Decimal` y solo con movimientos activos, por `transactionDate`.
- **Dónde se agrupa:** `_daily_totals` hace `GROUP BY DATE(transaction_date)` en la base.
- **Dónde se valida el período:** `series_limits` exige `fromDate ≤ toDate` y un máximo de 366 días.
- **Acceso:** token, `accounts.read` y `transactions.read`. La empresa sale del token, y una cuenta de otra empresa responde `ACCOUNT_NOT_FOUND` sin nombre ni importes. El rol CONSULTA ve las gráficas.

**Gráficas:**

| Vista | Gráfica | Pregunta que responde | Datos |
| --- | --- | --- | --- |
| Por cuenta | Barras de ingresos y egresos diarios + línea de saldo acumulado | ¿Cómo se movió la cuenta y cómo cambió su saldo? | `accountFinancialSeries` (se comprueba contra `accountBalance.closingBalance`) |
| Por cuenta | Barras horizontales de saldo inicial y final por cuenta; las finales negativas en rojo | ¿Qué cuentas concentran los saldos positivos o negativos? | `generalBalance.accounts` (la suma de cierres se comprueba contra `generalBalance.closingBalance`) |
| Empresa | Ingresos y egresos de todas las cuentas + saldo general acumulado, con los 7 indicadores de la actividad 1 | ¿Cómo se comportó la empresa en conjunto? | `companyFinancialSeries` y `generalBalance` |

Detalles de presentación:
- Los egresos llevan un patrón de rayas y el saldo es una línea con rombos, así que no se distinguen solo por el color.
- Los tooltips muestran montos con dos decimales en MXN.
- No hay animaciones.
- Hay estados de carga, de error y de "sin movimientos".
- Cada gráfica tiene la tabla de puntos en "Ver los puntos de la serie".

**Datos:** ver `datos_demo.md`.

```bash
python scripts/preparar_balances.py --password Lab-Balances-1
python scripts/preparar_matriz.py --password Lab-Balances-1
python scripts/preparar_demo.py --password Lab-Balances-1
python scripts/preparar_demo.py --password Lab-Balances-1 --reiniciar
```

1. `preparar_balances.py` carga los datos de control (G01 a G04).
2. `preparar_matriz.py` crea los usuarios de la matriz.
3. `preparar_demo.py` carga la empresa demo (4 cuentas, 6 conceptos y 58 movimientos en noviembre).
4. Con `--reiniciar` restaura la empresa demo.

**Usuarios demo** (contraseña: la que se indique al cargar): `admin@demo-graficas.com` (ADMINISTRADOR) y `consulta@demo-graficas.com` (CONSULTA).

**Operaciones y variables:**
- `SerieDeCuenta`, `SerieDeEmpresa` y `RegistrarMovimientoG10` están en `operaciones.graphql`.
- Sus variables están en `variables/graficas/`.

**Evidencias:** en `unidad3_actividad4/evidencias.md` (G01 a G10), con las capturas en `unidad3_actividad4/evidencias/`.

**Pruebas:** `python -m unittest tests.test_graficas -v`.

## Pendiente

Las mutations `createCompany` y `createCompanyAdmin` se exponen sin autenticación, ya que el administrador de plataforma todavía no existe como registro en el sistema. En una versión posterior quedarían protegidas por un rol de superusuario.
