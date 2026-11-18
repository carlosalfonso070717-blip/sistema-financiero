import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    CompanyMismatch,
    ConceptNotAllowed,
    IdempotencyKeyReused,
    InvalidAmount,
    TransactionNotFound,
    TransactionTypeMismatch,
    ValidationError,
)
from app.models import Account, AccountConcept, IdempotencyKey, Transaction
from app.models.transaction import TransactionType
from app.services.account_service import get_active_account_or_fail
from app.services.concept_service import get_active_concept_or_fail
from app.services.role_service import exigir_permiso


CENTAVO = Decimal("0.01")
# Numeric(18, 2): hasta 16 dígitos enteros.
MONTO_MAXIMO = Decimal("9999999999999999.99")


def to_utc_naive(value: datetime) -> datetime:
    """Las fechas se guardan en UTC sin zona (convención del proyecto).

    Un valor con zona se convierte a UTC; uno sin zona se toma como UTC.
    """
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc)
    return value.replace(tzinfo=None)


def _validar_monto(amount) -> Decimal:
    try:
        amount = Decimal(str(amount))
    except InvalidOperation:
        raise InvalidAmount("El monto no es un número válido.") from None
    if not amount.is_finite() or amount <= 0:
        raise InvalidAmount()
    if amount > MONTO_MAXIMO:
        raise InvalidAmount("El monto excede el máximo permitido.")
    if amount != amount.quantize(CENTAVO):
        raise InvalidAmount("El monto admite como máximo dos decimales.")
    return amount.quantize(CENTAVO)


OPERACION_CREAR = "createTransaction"


def _limpiar_llave(llave) -> str:
    llave = str(llave).strip()
    if not 1 <= len(llave) <= 100:
        raise ValidationError("La idempotencyKey debe tener entre 1 y 100 caracteres.")
    return llave


def _huella(**campos) -> str:
    """SHA-256 del cuerpo de la petición: identifica 'los mismos datos'."""
    texto = json.dumps(campos, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _buscar_llave(db: Session, company_id: str, llave: str) -> IdempotencyKey | None:
    return db.scalars(
        select(IdempotencyKey).where(
            IdempotencyKey.company_id == company_id,
            IdempotencyKey.operation == OPERACION_CREAR,
            IdempotencyKey.key == llave,
        )
    ).first()


def _reutilizar(db: Session, previa: IdempotencyKey, huella: str) -> Transaction:
    """Reintento: devuelve el movimiento que ya se guardó con esa llave."""
    if previa.request_hash != huella:
        raise IdempotencyKeyReused()
    return db.get(Transaction, previa.transaction_id)


def create_transaction(db: Session, *, actor_company_user_id, account_id,
                       concept_id, transaction_type, amount, transaction_date=None,
                       short_description=None, long_description=None,
                       idempotency_key=None) -> Transaction:
    amount = _validar_monto(amount)
    if transaction_date is not None:
        try:
            transaction_date = to_utc_naive(transaction_date)
        except (OverflowError, ValueError):
            raise ValidationError("La fecha de operación no es válida.") from None

    llave = huella = None
    if idempotency_key is not None:
        llave = _limpiar_llave(idempotency_key)
        # La llave es de la empresa de la sesión (la del token).
        sesion = exigir_permiso(db, actor_company_user_id, "transactions.write")
        huella = _huella(
            accountId=str(account_id), conceptId=str(concept_id),
            transactionType=TransactionType(transaction_type).value, amount=str(amount),
            transactionDate=transaction_date.isoformat() if transaction_date else None,
            shortDescription=short_description.strip() if short_description else None,
            longDescription=long_description.strip() if long_description else None,
        )
        previa = _buscar_llave(db, sesion.company_id, llave)
        if previa is not None:
            return _reutilizar(db, previa, huella)

    account = get_active_account_or_fail(db, account_id)
    concept = get_active_concept_or_fail(db, concept_id)

    if account.company_id != concept.company_id:
        raise CompanyMismatch("La cuenta y el concepto pertenecen a empresas distintas.")

    membership = exigir_permiso(
        db, actor_company_user_id, "transactions.write", company_id=account.company_id
    )

    relation = db.scalars(
        select(AccountConcept).where(
            AccountConcept.account_id == account.id,
            AccountConcept.concept_id == concept.id,
            AccountConcept.is_active.is_(True),
        )
    ).first()
    if relation is None:
        raise ConceptNotAllowed()

    tx_type = TransactionType(transaction_type)
    if tx_type.value != concept.concept_type.value:
        raise TransactionTypeMismatch(
            f"El concepto es de tipo {concept.concept_type.value} "
            f"y el movimiento se registró como {tx_type.value}."
        )

    transaction = Transaction(
        account_id=account.id,
        concept_id=concept.id,
        transaction_type=tx_type,
        amount=amount,
        # Fecha de operación: la que envía el cliente o el instante actual.
        # captured_at siempre lo asigna el servidor (valor por defecto del modelo).
        transaction_date=transaction_date or to_utc_naive(datetime.now(timezone.utc)),
        captured_by=membership.user_id,
        short_description=short_description.strip() if short_description else None,
        long_description=long_description.strip() if long_description else None,
    )
    db.add(transaction)
    if llave is not None:
        db.flush()  # para tener el id del movimiento
        db.add(IdempotencyKey(
            company_id=account.company_id, operation=OPERACION_CREAR, key=llave,
            request_hash=huella, transaction_id=transaction.id,
        ))

    try:
        # La llave y el movimiento se confirman en el mismo COMMIT.
        db.commit()
    except IntegrityError:
        # Dos peticiones con la misma llave al mismo tiempo: el índice único
        # deja pasar solo una. Esta se descarta y devuelve la que sí quedó.
        db.rollback()
        previa = _buscar_llave(db, account.company_id, llave) if llave else None
        if previa is None:
            raise
        return _reutilizar(db, previa, huella)
    db.refresh(transaction)
    return transaction


def list_transactions(db: Session, *, actor_company_user_id, account_id=None,
                      transaction_type=None, limit=None, offset=None) -> list[Transaction]:
    membership = exigir_permiso(db, actor_company_user_id, "transactions.read")
    # Solo se ven los movimientos de la empresa de la membresía.
    stmt = (
        select(Transaction)
        .join(Account, Account.id == Transaction.account_id)
        .where(
            Transaction.is_active.is_(True),
            Account.company_id == membership.company_id,
        )
    )
    if account_id is not None:
        stmt = stmt.where(Transaction.account_id == account_id)
    if transaction_type is not None:
        stmt = stmt.where(Transaction.transaction_type == TransactionType(transaction_type))
    stmt = stmt.order_by(Transaction.transaction_date.desc())
    if offset:
        stmt = stmt.offset(offset)
    if limit:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt))


def delete_transaction(db: Session, *, actor_company_user_id, transaction_id: str) -> Transaction:
    transaction = db.get(Transaction, transaction_id)
    if transaction is None or not transaction.is_active:
        raise TransactionNotFound()
    exigir_permiso(
        db, actor_company_user_id, "transactions.write",
        company_id=transaction.account.company_id,
    )
    transaction.is_active = False
    db.commit()
    db.refresh(transaction)
    return transaction
