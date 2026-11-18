from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from strawberry.fastapi import GraphQLRouter

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.graphql_api.context import get_context
from app.graphql_api.schema import schema
from app.models import (  # noqa: F401
    Account,
    AccountConcept,
    Company,
    CompanyUser,
    CompanyUserRole,
    Concept,
    IdempotencyKey,
    Permission,
    Role,
    RolePermission,
    Transaction,
    User,
)
from app.services.role_service import seed_access_catalog

if not settings.jwt_secret:
    raise RuntimeError(
        "Falta JWT_SECRET. Copia .env.example como .env y pon un secreto generado con: "
        'python -c "import secrets; print(secrets.token_hex(32))"'
    )

Base.metadata.create_all(bind=engine)

with SessionLocal() as db:
    seed_access_catalog(db)

DASHBOARD_DIR = Path(__file__).resolve().parent.parent / "dashboard"

app = FastAPI(title="Sistema Financiero - API GraphQL")

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
if origins:
    # Solo para desarrollo con el dashboard en otro puerto u origen.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

app.include_router(GraphQLRouter(schema, context_getter=get_context), prefix="/graphql")

# El dashboard financiero se sirve desde el mismo origen que el API: /dashboard/
app.mount("/dashboard", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")


@app.get("/")
def health():
    return {"status": "ok", "graphql": "/graphql", "dashboard": "/dashboard/"}


@app.get("/dashboard", include_in_schema=False)
def dashboard_redirect():
    return RedirectResponse("/dashboard/")
