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
