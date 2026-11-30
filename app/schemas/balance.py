from datetime import date
from decimal import Decimal

import strawberry


@strawberry.type
class AccountBalance:
    account_id: strawberry.ID
    account_name: str
    is_active: bool
    opening_balance: Decimal
    total_income: Decimal
    total_expense: Decimal
    profit: Decimal
    closing_balance: Decimal
    is_in_red: bool

    @classmethod
    def from_result(cls, r) -> "AccountBalance":
        return cls(
            account_id=strawberry.ID(r.account_id),
            account_name=r.account_name,
            is_active=r.is_active,
            opening_balance=r.opening_balance,
            total_income=r.total_income,
            total_expense=r.total_expense,
            profit=r.profit,
            closing_balance=r.closing_balance,
            is_in_red=r.is_in_red,
        )


@strawberry.type
class GeneralBalance:
    company_id: strawberry.ID
    currency: str
    from_date: date
    to_date: date
    opening_balance: Decimal
    total_income: Decimal
    total_expense: Decimal
    profit: Decimal
    closing_balance: Decimal
    is_in_red: bool
    accounts_in_red: int
    accounts: list[AccountBalance]

    @classmethod
    def from_result(cls, r) -> "GeneralBalance":
        return cls(
            company_id=strawberry.ID(r.company_id),
            currency=r.currency,
            from_date=r.from_date,
            to_date=r.to_date,
            opening_balance=r.opening_balance,
            total_income=r.total_income,
            total_expense=r.total_expense,
            profit=r.profit,
            closing_balance=r.closing_balance,
            is_in_red=r.is_in_red,
            accounts_in_red=r.accounts_in_red,
            accounts=[AccountBalance.from_result(a) for a in r.accounts],
        )


# Unidad III · Actividad 4: series diarias para las gráficas.

@strawberry.type
class FinancialPoint:
    date: date
    total_income: Decimal
    total_expense: Decimal
    net: Decimal
    balance: Decimal

    @classmethod
    def from_result(cls, p) -> "FinancialPoint":
        return cls(date=p.date, total_income=p.total_income, total_expense=p.total_expense,
                   net=p.net, balance=p.balance)


@strawberry.type
class AccountFinancialSeries:
    account_id: strawberry.ID
    account_name: str
    currency: str
    from_date: date
    to_date: date
    opening_balance: Decimal
    closing_balance: Decimal
    points: list[FinancialPoint]

    @classmethod
    def from_result(cls, r) -> "AccountFinancialSeries":
        return cls(
            account_id=strawberry.ID(r.account_id),
            account_name=r.account_name,
            currency=r.currency,
            from_date=r.from_date,
            to_date=r.to_date,
            opening_balance=r.opening_balance,
            closing_balance=r.closing_balance,
            points=[FinancialPoint.from_result(p) for p in r.points],
        )


@strawberry.type
class CompanyFinancialSeries:
    company_id: strawberry.ID
    currency: str
    from_date: date
    to_date: date
    opening_balance: Decimal
    closing_balance: Decimal
    points: list[FinancialPoint]

    @classmethod
    def from_result(cls, r) -> "CompanyFinancialSeries":
        return cls(
            company_id=strawberry.ID(r.company_id),
            currency=r.currency,
            from_date=r.from_date,
            to_date=r.to_date,
            opening_balance=r.opening_balance,
            closing_balance=r.closing_balance,
            points=[FinancialPoint.from_result(p) for p in r.points],
        )
