from datetime import date
from decimal import Decimal
from pydantic import BaseModel, Field


class FinancialStatementRowInput(BaseModel):
    external_reference: str | None = Field(default=None, max_length=120)
    amount: Decimal
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    transaction_date: date
    description: str | None = Field(default=None, max_length=500)


class FinancialStatementImportInput(BaseModel):
    source_name: str = Field(min_length=1, max_length=180)
    rows: list[FinancialStatementRowInput] = Field(min_length=1, max_length=500)
