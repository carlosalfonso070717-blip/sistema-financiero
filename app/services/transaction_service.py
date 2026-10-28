from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import (
    CompanyMismatch,
    ConceptNotAllowed,
    InvalidAmount,
    TransactionNotFound,
    TransactionTypeMismatch,
    ValidationError,
)
from app.models import Account, AccountConcept, Transaction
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


def create_transaction(db: Session, *, actor_company_user_id, account_id,
                       concept_id, transaction_type, amount, transaction_date=None,
                       short_description=None, long_description=None) -> Transaction:
    amount = _validar_monto(amount)
    if transaction_date is not None:
        try:
            transaction_date = to_utc_naive(transaction_date)
        except (OverflowError, ValueError):
            raise ValidationError("La fecha de operación no es válida.") from None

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
    db.commit()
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
