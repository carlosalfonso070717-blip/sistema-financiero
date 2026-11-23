"""Unidad III · Actividad 3 · Matriz de roles y permisos y asignación del puesto.

Ejecutar desde la raíz del proyecto:
    python -m unittest tests.test_matriz -v
"""
import unittest

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.services import company_service, role_service, user_service

PASSWORD = "Prueba-Matriz-1"

MATRIZ_INICIAL = {
    "ADMINISTRADOR": {"company.users.read", "company.users.write", "accounts.read", "accounts.write",
                      "concepts.read", "concepts.write", "transactions.read", "transactions.write",
                      "roles.read", "roles.write"},
    "CONTADOR": {"company.users.read", "accounts.read", "accounts.write", "concepts.read",
                 "concepts.write", "transactions.read", "transactions.write", "roles.read"},
    "CAPTURISTA": {"accounts.read", "concepts.read", "transactions.read", "transactions.write"},
    "CONSULTA": {"company.users.read", "accounts.read", "concepts.read", "transactions.read"},
}


class MatrizTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        with SessionLocal() as db:
            empresa = company_service.create_company(db, name="Empresa Matriz")
            admin = user_service.create_company_admin(
                db, company_id=empresa.id, name="Ana", email="ana@matriz.com", password=PASSWORD)
            ids = {}
            for nombre, rol in (("Luis", "CONTADOR"), ("Maria", "CAPTURISTA"), ("Pedro", None)):
                m = user_service.create_company_user(
                    db, actor_company_user_id=admin.id, company_id=empresa.id, name=nombre,
                    email=f"{nombre.lower()}@matriz.com", password=PASSWORD)
                if rol:
                    role_service.assign_role(
                        db, actor_company_user_id=admin.id, company_user_id=m.id,
                        role_id=role_service.get_role_by_code_or_fail(db, rol).id)
                ids[nombre] = m.id
            cls.admin, cls.ids = admin.id, ids

    def gql(self, query, variables=None, correo=None):
        headers = {}
        if correo:
            r = self.client.post("/graphql", json={"query": (
                f'mutation {{ login(input: {{ email: "{correo}", password: "{PASSWORD}" }}) {{ token }} }}'
            )}).json()
            headers["Authorization"] = f"Bearer {r['data']['login']['token']}"
        return self.client.post("/graphql", json={"query": query, "variables": variables or {}},
                                headers=headers).json()

    def codigo(self, r):
        return r["errors"][0]["extensions"]["code"]

    def matriz(self, correo="ana@matriz.com"):
        r = self.gql("{ roles(activeOnly: true) { id code } }", correo=correo)
        matriz = {}
        for rol in r["data"]["roles"]:
            filas = self.gql("query($r: ID!) { rolePermissions(roleId: $r) { isActive permission { code } } }",
                             {"r": rol["id"]}, correo)["data"]["rolePermissions"]
            matriz[rol["code"]] = {f["permission"]["code"] for f in filas if f["isActive"]}
        return matriz

    def test_la_matriz_requiere_token_y_roles_read(self):
        for q in ("{ roles { code } }", "{ permissions { code } }"):
            self.assertEqual(self.codigo(self.gql(q)), "UNAUTHENTICATED")
            self.assertEqual(self.codigo(self.gql(q, correo="maria@matriz.com")), "PERMISSION_DENIED")
        # El contador tiene roles.read: lee la matriz.
        self.assertEqual(self.matriz("luis@matriz.com"), MATRIZ_INICIAL)

    def test_matriz_inicial(self):
        self.assertEqual(self.matriz(), MATRIZ_INICIAL)

    def test_el_contador_no_guarda(self):
        roles = {r["code"]: r["id"] for r in self.gql("{ roles { id code } }", correo="luis@matriz.com")["data"]["roles"]}
        r = self.gql("mutation($i: SetRolePermissionsInput!) { setRolePermissions(input: $i) { changed } }",
                     {"i": {"roleId": roles["CONSULTA"], "permissionIds": []}}, "luis@matriz.com")
        self.assertEqual(self.codigo(r), "PERMISSION_DENIED")

    def test_no_se_crean_roles_ni_permisos_sin_roles_write(self):
        self.assertEqual(self.codigo(self.gql(
            'mutation { createRole(input: { code: "X", name: "X" }) { id } }')), "UNAUTHENTICATED")
        self.assertEqual(self.codigo(self.gql(
            'mutation { createPermission(input: { code: "x.read", name: "X" }) { id } }',
            correo="luis@matriz.com")), "PERMISSION_DENIED")

    def test_asignar_puesto_deja_un_rol_y_no_toca_isadmin_ni_la_matriz(self):
        roles = {r["code"]: r["id"] for r in self.gql("{ roles { id code } }", correo="ana@matriz.com")["data"]["roles"]}
        antes = self.matriz()
        r = self.gql("""mutation($i: AssignRoleInput!) { assignRole(input: $i) {
            isActive role { code } companyUser { isAdmin } } }""",
                     {"i": {"companyUserId": self.ids["Pedro"], "roleId": roles["CAPTURISTA"]}}, "ana@matriz.com")
        r = r["data"]["assignRole"]
        self.assertEqual(r["role"]["code"], "CAPTURISTA")
        self.assertFalse(r["companyUser"]["isAdmin"])
        self.assertEqual(self.matriz(), antes, "cambiar el puesto no mueve las celdas")
        with SessionLocal() as db:
            from app.models import CompanyUserRole
            activos = db.query(CompanyUserRole).filter_by(company_user_id=self.ids["Pedro"], is_active=True).count()
        self.assertEqual(activos, 1)
        # Pedro vuelve a Consulta para no afectar otras pruebas.
        self.gql("mutation($i: AssignRoleInput!) { assignRole(input: $i) { isActive } }",
                 {"i": {"companyUserId": self.ids["Pedro"], "roleId": roles["CONSULTA"]}}, "ana@matriz.com")

    def test_el_administrador_principal_conserva_su_rol(self):
        roles = {r["code"]: r["id"] for r in self.gql("{ roles { id code } }", correo="ana@matriz.com")["data"]["roles"]}
        r = self.gql("mutation($i: AssignRoleInput!) { assignRole(input: $i) { isActive } }",
                     {"i": {"companyUserId": self.admin, "roleId": roles["CONSULTA"]}}, "ana@matriz.com")
        self.assertEqual(self.codigo(r), "VALIDATION_ERROR")


if __name__ == "__main__":
    unittest.main()
