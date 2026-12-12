from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional


# Category Models
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = None

class CategoryResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    
    class Config:
        from_attributes = True


# Budget Models
class BudgetCreate(BaseModel):
    category_id: int
    amount: float = Field(..., gt=0)
    period_start: date
    period_end: date

class BudgetResponse(BaseModel):
    id: int
    category_id: int
    amount: float
    period_start: date
    period_end: date
    
    class Config:
        from_attributes = True


# Expense Models
class ExpenseCreate(BaseModel):
    """Note: Frontend sends data as dict, so Pydantic validation is bypassed."""
    description: Optional[str] = None  # Required but validated in main.py
    category_name: str
    amount: float
    date: Optional[str] = None  # Format: "YYYY-MM-DD", optional defaults to today

    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v

class ExpenseResponse(BaseModel):
    id: int
    description: str
    category_id: int
    amount: float
    date: date
    
    class Config:
        from_attributes = True


# Transaction Models (for future bank card integration)
class BankCardCreate(BaseModel):
    name: Optional[str] = Field(None, max_length=30)
    currency: str = "USD"  # Default currency

class BankCardResponse(BaseModel):
    id: int
    name: Optional[str] = None
    currency: str
    
    class Config:
        from_attributes = True


# Statistics Response (for GET /expenses/stats endpoint)
class StatisticSummary(BaseModel):
    period_start: date
    period_end: date
    total_expenses: float
    total_income: Optional[float] = None  # If future income tracking is added
    budget_total: Optional[float] = None  # Total budget for the period

