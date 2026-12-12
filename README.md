# Personal Expense & Budget Tracker

A local-first Personal Expense & Budget Tracker built with **FastAPI**, **SQLite**, **Tailwind CSS**, and **Chart.js** (formatted in Indian Rupees `₹`).

## Features
- **Monthly Income & Auto-Budgeting:** Set a monthly income pool, auto-distribute across categories, and track allocation progress.
- **Category Budgets:** Custom monthly limits with live progress bars per category.
- **Expense Logging & Analytics:** Add/delete expenses with payment modes (UPI, Card, Cash), interactive Doughnut & Bar charts, and daily safe-to-spend metrics.

## Quick Start
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
