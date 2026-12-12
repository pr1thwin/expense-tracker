import os
import sqlite3
from datetime import datetime, timedelta
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "expense_tracker.db")

DEFAULT_BUDGETS = {
    "Food & Dining": 10000.0,
    "Transport": 4000.0,
    "Shopping": 5000.0,
    "Bills & Utilities": 6000.0,
    "Entertainment": 3000.0,
    "Health & Fitness": 3000.0,
    "Other": 2000.0,
}


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_name TEXT UNIQUE NOT NULL,
            monthly_limit REAL NOT NULL DEFAULT 0.0
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            category_name TEXT NOT NULL,
            description TEXT DEFAULT '',
            payment_mode TEXT DEFAULT 'UPI',
            date TEXT NOT NULL
        )
    """)
    for category, limit in DEFAULT_BUDGETS.items():
        cursor.execute(
            "INSERT OR IGNORE INTO budgets (category_name, monthly_limit) VALUES (?, ?)",
            (category, limit),
        )
    conn.commit()
    conn.close()


init_db()


def get_all_budgets() -> list[dict]:
    conn = get_connection()
    rows = conn.execute("SELECT id, category_name, monthly_limit FROM budgets ORDER BY category_name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_category_budget(category_name: str) -> Optional[dict]:
    conn = get_connection()
    row = conn.execute(
        "SELECT id, category_name, monthly_limit FROM budgets WHERE category_name = ?",
        (category_name,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def update_category_budget(category_name: str, budget: float) -> dict:
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO budgets (category_name, monthly_limit) VALUES (?, ?)
        ON CONFLICT(category_name) DO UPDATE SET monthly_limit = excluded.monthly_limit
        """,
        (category_name, budget),
    )
    conn.commit()
    conn.close()
    return {"category_name": category_name, "monthly_limit": budget}


def get_all_expenses(
    category_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> list[dict]:
    conn = get_connection()
    query = "SELECT id, amount, category_name, description, payment_mode, date FROM expenses WHERE 1=1"
    params: list = []
    if category_id and category_id != "All":
        query += " AND category_name = ?"
        params.append(category_id)
    if start_date:
        query += " AND date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date <= ?"
        params.append(end_date)
    query += " ORDER BY date DESC, id DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_expense(expense_data: dict) -> int:
    conn = get_connection()
    date_str = expense_data.get("date") or datetime.now().strftime("%Y-%m-%d")
    cursor = conn.execute(
        """
        INSERT INTO expenses (amount, category_name, description, payment_mode, date)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            float(expense_data["amount"]),
            expense_data["category_name"],
            expense_data.get("description", ""),
            expense_data.get("payment_mode", "UPI"),
            date_str,
        ),
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return new_id


def delete_expense(expense_id: int) -> bool:
    conn = get_connection()
    cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def _month_bounds(month: str) -> tuple[str, str]:
    year, month_num = map(int, month.split("-"))
    start_date = f"{year}-{month_num:02d}-01"
    next_month = datetime(year + 1, 1, 1) if month_num == 12 else datetime(year, month_num + 1, 1)
    end_date = (next_month - timedelta(days=1)).strftime("%Y-%m-%d")
    return start_date, end_date


def get_monthly_summary(month: str) -> dict:
    start_date, end_date = _month_bounds(month)
    conn = get_connection()
    total_budget = conn.execute("SELECT COALESCE(SUM(monthly_limit), 0) FROM budgets").fetchone()[0]
    total_spent = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE date >= ? AND date <= ?",
        (start_date, end_date),
    ).fetchone()[0]
    conn.close()
    remaining = max(0.0, total_budget - total_spent)
    utilization = round((total_spent / total_budget) * 100, 1) if total_budget > 0 else 0.0
    return {
        "month": month,
        "total_budget": total_budget,
        "total_spent": total_spent,
        "remaining_balance": remaining,
        "budget_utilization": utilization,
    }


def get_daily_safe_to_spend(month: str) -> float:
    summary = get_monthly_summary(month)
    _, end_date = _month_bounds(month)
    today = datetime.now().date()
    end_dt = datetime.strptime(end_date, "%Y-%m-%d").date()
    days_left = max(1, (end_dt - today).days + 1) if today <= end_dt else 1
    return round(summary["remaining_balance"] / days_left, 2)


def get_charts_data(month: str) -> dict:
    start_date, end_date = _month_bounds(month)
    conn = get_connection()
    budgets = conn.execute("SELECT category_name, monthly_limit FROM budgets ORDER BY category_name").fetchall()
    spent_rows = conn.execute(
        """
        SELECT category_name, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE date >= ? AND date <= ?
        GROUP BY category_name
        """,
        (start_date, end_date),
    ).fetchall()
    conn.close()
    spent_map = {r["category_name"]: r["total"] for r in spent_rows}
    categories = [r["category_name"] for r in budgets]
    budget_values = [r["monthly_limit"] for r in budgets]
    spent_values = [spent_map.get(c, 0.0) for c in categories]
    return {
        "labels": categories,
        "budgets": budget_values,
        "spent": spent_values,
        "by_category": spent_map,
    }