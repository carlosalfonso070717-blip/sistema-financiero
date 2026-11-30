"""Balance por cuenta y balance general, calculados desde los movimientos.

No hay tabla de balances: cada consulta suma los movimientos activos y no
modifica ninguna fila. Todas las cantidades son MXN y las fechas son UTC.
"""
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import Numeric, and_, case, func, select, type_coerce
from sqlalchemy.orm import Session

from app.core.errors import AccountNotFound, ValidationError
from app.models import Account, Transaction
from app.models.transaction import TransactionType
from app.services.role_service import exigir_permiso

MONEDA = "MXN"
CERO = Decimal("0.00")
CENTAVO = Decimal("0.01")
CUENTA_NO_DISPONIBLE = "Cuenta no disponible."


def _money(value) -> Decimal:
    """Convierte el resultado de la base a Decimal con dos decimales, sin pasar por float."""
    if value is None:
        return CERO
    return Decimal(str(value)).quantize(CENTAVO)


@dataclass
class AccountBalanceResult:
    account_id: str
    account_name: str
    is_active: bool
    opening_balance: Decimal
    total_income: Decimal
    total_expense: Decimal

    @property
    def profit(self) -> Decimal:
        return self.total_income - self.total_expense

    @property
    def closing_balance(self) -> Decimal:
        return self.opening_balance + self.profit

    @property
    def is_in_red(self) -> bool:
        # Cero no es estar en números rojos.
        return self.closing_balance < 0


@dataclass
class GeneralBalanceResult:
    company_id: str
    from_date: date
    to_date: date
    accounts: list[AccountBalanceResult]
    currency: str = MONEDA

    def _total(self, attr: str) -> Decimal:
        return sum((getattr(a, attr) for a in self.accounts), CERO)

    @property
    def opening_balance(self) -> Decimal:
        return self._total("opening_balance")

    @property
    def total_income(self) -> Decimal:
        return self._total("total_income")

    @property
    def total_expense(self) -> Decimal:
        return self._total("total_expense")

    @property
    def profit(self) -> Decimal:
        return self.total_income - self.total_expense

    @property
    def closing_balance(self) -> Decimal:
        return self.opening_balance + self.profit

    @property
    def is_in_red(self) -> bool:
        return self.closing_balance < 0

    @property
    def accounts_in_red(self) -> int:
        return sum(1 for a in self.accounts if a.is_in_red)


def period_limits(from_date: date, to_date: date) -> tuple[datetime, datetime]:
    """Días completos en UTC: [fromDate 00:00, día siguiente a toDate 00:00)."""
    if from_date > to_date:
        raise ValidationError("fromDate no puede ser posterior a toDate.")
    start = datetime.combine(from_date, time.min)
    end = datetime.combine(to_date + timedelta(days=1), time.min)
    return start, end


def _calculate(db: Session, company_id: str, start: datetime, end: datetime,
               account_id: str | None = None) -> list[AccountBalanceResult]:
    """Una sola consulta agregada por cuenta, partiendo de las cuentas (LEFT JOIN)."""
    is_income = Transaction.transaction_type == TransactionType.INCOME
    is_expense = Transaction.transaction_type == TransactionType.EXPENSE
    before = Transaction.transaction_date < start
    in_period = Transaction.transaction_date >= start  # el límite superior va en el JOIN
    signed_amount = case((is_income, Transaction.amount), else_=-Transaction.amount)

    def total(expr):
        return type_coerce(func.sum(expr), Numeric(18, 2))

    stmt = (
        select(
            Account.id,
            Account.name,
            Account.is_active,
            total(case((before, signed_amount), else_=0)).label("opening"),
            total(case((and_(in_period, is_income), Transaction.amount), else_=0)).label("income"),
            total(case((and_(in_period, is_expense), Transaction.amount), else_=0)).label("expense"),
        )
        .select_from(Account)
        # Los filtros del movimiento van en la condición del JOIN y no en WHERE,
        # para que una cuenta sin movimientos siga apareciendo con ceros.
        .outerjoin(
            Transaction,
            and_(
                Transaction.account_id == Account.id,
                Transaction.is_active.is_(True),
                Transaction.transaction_date < end,
            ),
        )
        .where(Account.company_id == company_id)
        .group_by(Account.id, Account.name, Account.is_active)
        .order_by(Account.id)
    )
    if account_id is not None:
        stmt = stmt.where(Account.id == account_id)

    return [
        AccountBalanceResult(
            account_id=row.id,
            account_name=row.name,
            is_active=row.is_active,
            opening_balance=_money(row.opening),
            total_income=_money(row.income),
            total_expense=_money(row.expense),
        )
        for row in db.execute(stmt)
    ]


def _company_of_reader(db: Session, actor_company_user_id: str) -> str:
    """Los balances exigen leer cuentas y movimientos; la empresa sale de la membresía."""
    membership = exigir_permiso(db, actor_company_user_id, "accounts.read")
    exigir_permiso(db, actor_company_user_id, "transactions.read")
    return membership.company_id


def account_balance(db: Session, *, actor_company_user_id, account_id, from_date: date,
                    to_date: date) -> AccountBalanceResult:
    company_id = _company_of_reader(db, actor_company_user_id)
    start, end = period_limits(from_date, to_date)
    try:
        account_id = str(uuid.UUID(str(account_id)))
    except ValueError:
        raise AccountNotFound(CUENTA_NO_DISPONIBLE) from None

    rows = _calculate(db, company_id, start, end, account_id=account_id)
    if not rows:
        # Inexistente o de otra empresa: el mismo error, sin revelar datos.
        raise AccountNotFound(CUENTA_NO_DISPONIBLE)
    return rows[0]


def general_balance(db: Session, *, actor_company_user_id, from_date: date,
                    to_date: date) -> GeneralBalanceResult:
    company_id = _company_of_reader(db, actor_company_user_id)
    start, end = period_limits(from_date, to_date)
    return GeneralBalanceResult(
        company_id=company_id,
        from_date=from_date,
        to_date=to_date,
        accounts=_calculate(db, company_id, start, end),
    )


# ---------------------------------------------------------------------------
# Unidad III · Actividad 4: series diarias para las gráficas.
#
# accountBalance y generalBalance siguen siendo la referencia de los totales.
# Las series agregan los movimientos por día (GROUP BY en la base) y recorren
# el período en Python para que cada día aparezca una vez, aunque valga cero.
# ---------------------------------------------------------------------------

MAX_DIAS_SERIE = 366


@dataclass
class FinancialPointResult:
    date: date
    total_income: Decimal
    total_expense: Decimal
    balance: Decimal

    @property
    def net(self) -> Decimal:
        return self.total_income - self.total_expense


@dataclass
class AccountFinancialSeriesResult:
    account_id: str
    account_name: str
    from_date: date
    to_date: date
    opening_balance: Decimal
    closing_balance: Decimal
    points: list[FinancialPointResult]
    currency: str = MONEDA


@dataclass
class CompanyFinancialSeriesResult:
    company_id: str
    from_date: date
    to_date: date
    opening_balance: Decimal
    closing_balance: Decimal
    points: list[FinancialPointResult]
    currency: str = MONEDA


def series_limits(from_date: date, to_date: date) -> tuple[datetime, datetime]:
    """Mismo período que los balances, con un tope de días para no dibujar series enormes."""
    start, end = period_limits(from_date, to_date)
    if (to_date - from_date).days + 1 > MAX_DIAS_SERIE:
        raise ValidationError(f"El período de una gráfica no puede pasar de {MAX_DIAS_SERIE} días.")
    return start, end


def _as_date(value) -> date:
    # SQLite devuelve DATE() como texto 'YYYY-MM-DD'; MySQL devuelve un date.
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _daily_totals(db: Session, company_id: str, start: datetime, end: datetime,
                  account_id: str | None = None) -> dict[date, tuple[Decimal, Decimal]]:
    """Ingresos y egresos activos de cada día del período, agrupados en la base."""
    day = func.date(Transaction.transaction_date)
    is_income = Transaction.transaction_type == TransactionType.INCOME
    is_expense = Transaction.transaction_type == TransactionType.EXPENSE

    def total(expr):
        return type_coerce(func.sum(expr), Numeric(18, 2))

    stmt = (
        select(
            day.label("dia"),
            total(case((is_income, Transaction.amount), else_=0)).label("income"),
            total(case((is_expense, Transaction.amount), else_=0)).label("expense"),
        )
        .join(Account, Account.id == Transaction.account_id)
        .where(
            Account.company_id == company_id,
            Transaction.is_active.is_(True),
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end,
        )
        .group_by(day)
    )
    if account_id is not None:
        stmt = stmt.where(Transaction.account_id == account_id)
    return {_as_date(r.dia): (_money(r.income), _money(r.expense)) for r in db.execute(stmt)}


def _build_points(opening: Decimal, totals: dict, from_date: date,
                  to_date: date) -> list[FinancialPointResult]:
    """Un punto por día en orden ascendente; el saldo parte del inicial y suma el net del día."""
    points, balance, day = [], opening, from_date
    while day <= to_date:
        income, expense = totals.get(day, (CERO, CERO))
        balance = balance + income - expense
        points.append(FinancialPointResult(day, income, expense, balance))
        day += timedelta(days=1)
    return points


def account_financial_series(db: Session, *, actor_company_user_id, account_id,
                             from_date: date, to_date: date) -> AccountFinancialSeriesResult:
    company_id = _company_of_reader(db, actor_company_user_id)
    start, end = series_limits(from_date, to_date)
    try:
        account_id = str(uuid.UUID(str(account_id)))
    except ValueError:
        raise AccountNotFound(CUENTA_NO_DISPONIBLE) from None

    rows = _calculate(db, company_id, start, end, account_id=account_id)
    if not rows:
        # Inexistente o de otra empresa: el mismo error que accountBalance.
        raise AccountNotFound(CUENTA_NO_DISPONIBLE)
    account = rows[0]
    points = _build_points(account.opening_balance,
                           _daily_totals(db, company_id, start, end, account_id),
                           from_date, to_date)
    return AccountFinancialSeriesResult(
        account_id=account.account_id,
        account_name=account.account_name,
        from_date=from_date,
        to_date=to_date,
        opening_balance=account.opening_balance,
        closing_balance=account.closing_balance,
        points=points,
    )


def company_financial_series(db: Session, *, actor_company_user_id, from_date: date,
                             to_date: date) -> CompanyFinancialSeriesResult:
    company_id = _company_of_reader(db, actor_company_user_id)
    start, end = series_limits(from_date, to_date)
    general = GeneralBalanceResult(company_id, from_date, to_date,
                                   _calculate(db, company_id, start, end))
    points = _build_points(general.opening_balance,
                           _daily_totals(db, company_id, start, end),
                           from_date, to_date)
    return CompanyFinancialSeriesResult(
        company_id=company_id,
        from_date=from_date,
        to_date=to_date,
        opening_balance=general.opening_balance,
        closing_balance=general.closing_balance,
        points=points,
    )
