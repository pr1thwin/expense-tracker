from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime
import os
from pathlib import Path

from database import (
    get_all_budgets, get_category_budget, update_category_budget,
    get_all_expenses, delete_expense, get_monthly_summary,
    get_daily_safe_to_spend, get_charts_data, add_expense
)

app = FastAPI(
    title="Expense Tracker API",
    description="A personal expense and budget tracker",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Add static files directory for serving frontend/index.html at root
BASE_DIR = Path(__file__).resolve().parent.parent  # expense-tracker root
frontend_dir = BASE_DIR / "frontend"

@app.get("/")
async def read_root():
    """Serve the frontend index.html at the root route."""
    file_path = frontend_dir / "index.html"
    
    if not file_path.exists():
        return HTMLResponse(content="<html><body><h1>Expense Tracker</h1><p>Please ensure frontend/index.html exists.</p></body></html>", status_code=200)
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        
        return HTMLResponse(content=html_content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading index.html: {str(e)}")



# Pydantic models for request validation
class ExpenseCreate(BaseModel):
    amount: float
    category_name: str
    description: Optional[str] = ""
    payment_mode: Optional[str] = "Cash"
    date: Optional[str] = None
    
    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v):
        if v < 0:
            raise ValueError("Amount must be non-negative")
        return v


class BudgetUpdate(BaseModel):
    budget: float


class DateFilter(BaseModel):
    month: str  # Format: "YYYY-MM"


# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    # Database is initialized lazily by get_connection()
    pass


# Budget endpoints
@app.get("/api/budgets", response_model=list[dict])
def read_budgets():
    """Get all category budgets."""
    return get_all_budgets()


@app.get("/api/budgets/{category_name}", response_model=dict)
def read_category_budget(category_name: str):
    """Get budget for a specific category."""
    data = get_category_budget(category_name)
    if not data:
        raise HTTPException(status_code=404, detail=f"Category '{category_name}' not found")
    return data


@app.post("/api/budgets/{category_name}", response_model=dict)
def update_category_budget_endpoint(category_name: str, budget_data: BudgetUpdate):
    """Update the monthly budget for a category."""
    if not get_category_budget(category_name):
        raise HTTPException(status_code=404, detail=f"Category '{category_name}' not found")
    
    success = update_category_budget(category_name, budget_data.budget)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to update budget")
    
    return {"success": True, "budget": budget_data.budget}


# Expense endpoints
@app.get("/api/expenses", response_model=list[dict])
def read_expenses(
    category_name: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all expenses with optional filtering.
    
    Query params:
    - category_name: Filter by category name (e.g., "Food & Dining")
    - month: Filter by month in YYYY-MM format (e.g., "2024-01")
    """
    # Convert category_name to id for database query
    category_id = None
    if category_name:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM categories WHERE name = ?", (category_name,))
        row = cursor.fetchone()
        conn.close()
        if row:
            category_id = row["id"]
    
    expenses = get_all_expenses(category_id=category_id)
    
    # Filter by month if specified
    if month:
        current_year_month = datetime.now().strftime("%Y-%m")
        target_year_month = month
        start_date = f"{target_year_month}-01"
        end_date = f"{target_year_month}-31"
        
        expenses = get_all_expenses(category_id=category_id, start_date=start_date, end_date=end_date)
    
    return expenses


@app.delete("/api/expenses/{expense_id}", response_model=dict)
def delete_expense_endpoint(expense_id: int):
    """Delete an expense by ID."""
    success = delete_expense(expense_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Expense with ID {expense_id} not found")
    return {"success": True, "message": f"Expense {expense_id} deleted"}


@app.post("/api/expenses", response_model=dict)
def add_expense_endpoint(expense_data: dict):
    """Add a new expense.
    
    Accepts JSON fields from frontend:
    - amount (float)
    - category_name (str)
    - description (str, optional)
    - payment_mode (str, default "Cash")
    - date (str in YYYY-MM-DD format, optional defaults to today)
    """
    try:
        new_id = add_expense({
            "amount": expense_data["amount"],
            "category_name": expense_data["category_name"],
            "description": expense_data.get("description", ""),
            "payment_mode": expense_data.get("payment_mode", "Cash"),
            "date": expense_data.get("date") or datetime.now().strftime("%Y-%m-%d")
        })
        return {"success": True, "expense_id": new_id}
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"Missing required field: {e}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Summary and Dashboard endpoints
@app.get("/api/summary", response_model=dict)
def get_summary(month: Optional[str] = None):
    """Get dashboard summary including budgets, spent amount, remaining balance."""
    if not month:
        month = datetime.now().strftime("%Y-%m")
    
    summary = get_monthly_summary(month)
    daily_safe_spend = get_daily_safe_to_spend(month)
    
    return {
        **summary,
        "daily_safe_to_spend": daily_safe_spend,
        "month": month
    }


@app.get("/api/charts", response_model=dict)
def get_charts_data(month: Optional[str] = None):
    """Get data for the spending breakdown chart."""
    if not month:
        month = datetime.now().strftime("%Y-%m")
    
    return get_charts_data(month)

