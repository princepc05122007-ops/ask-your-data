# ask-your-data
Chat with your SQL database in plain English. Features schema-grounded query generation, read-only safety validation, automated error recovery, and instant Plotly visualizations.

# 💬 Ask Your Data — Chat with Your Database in Plain English

An AI data analyst that turns questions like *"Which city had the highest returns last month?"* into a **safe, validated SQL query**, runs it, and shows an **interactive chart + table** in seconds — no SQL knowledge needed.

> Replaces the "message the analyst and wait 2 days" loop for managers, marketers and founders.

## Features

- **Natural language → SQL** using an LLM grounded on the real database schema (tables, columns, keys, sample rows).
- **Safety lock (AST-based):** every query is parsed with `sqlglot`; anything that is not a single read-only `SELECT` (DROP, DELETE, UPDATE, stacked statements, PRAGMA, ATTACH…) is blocked. The database is *also* opened in SQLite read-only mode (defence in depth).
- **Self-healing auto-fix loop:** if the database returns an error (e.g. wrong column), the error is fed back to the LLM, which corrects its own query — the user never sees the failure.
- **Automatic charting:** the model picks bar / line / pie / scatter / table; the code validates the choice against the real result columns and falls back gracefully.
- **Transparent:** "Show SQL" dropdown lets anyone verify the logic; shows retry count and latency.
- **Tested:** 25 unit tests, including a scripted LLM to deterministically test the auto-fix loop and the safety lock.

## Architecture

```
 User question
      │
      ▼
 ┌───────────────┐   schema + sample rows   ┌──────────┐
 │  QueryEngine  │ ───────────────────────▶ │   LLM    │
 │ (engine.py)   │ ◀─────── JSON {sql, chart} ──────────┘
 └──────┬────────┘
        │ 1. validate_readonly()  (safety.py, sqlglot AST)  ── unsafe ──▶ refuse
        │ 2. execute on read-only SQLite connection
        │ 3. DB error? ──▶ send error back to LLM ──▶ retry (max 2)
        ▼
  DataFrame ──▶ charts.py (Plotly) ──▶ Streamlit UI (table + chart + "Show SQL")
```

| File | Responsibility |
|---|---|
| `src/ask_your_data/schema.py` | Builds the database "map" given to the LLM |
| `src/ask_your_data/llm.py` | Prompt + provider client (swappable via a tiny `LLM` protocol) |
| `src/ask_your_data/safety.py` | Read-only SQL validator |
| `src/ask_your_data/engine.py` | Orchestration + auto-fix loop |
| `src/ask_your_data/charts.py` | Chart selection/validation + Plotly figures |
| `app.py` | Streamlit chat UI |
| `scripts/make_sample_db.py` | Generates a demo e-commerce database (customers, products, orders, order_items) |

## Quickstart

```bash
git clone https://github.com/<your-username>/ask-your-data.git
cd ask-your-data
pip install -r requirements.txt

cp .env.example .env            # then put your ANTHROPIC_API_KEY in it
export ANTHROPIC_API_KEY=...    # (or set it in your shell)

python scripts/make_sample_db.py   # creates data/shop.db
PYTHONPATH=src streamlit run app.py
```

Run tests: `python -m pytest`

### Use your own database
Point `ASK_YOUR_DATA_DB` at any SQLite file. (Other SQL engines: swap `QueryEngine._connect` and the sqlglot `dialect`.)

## Example questions
- Which city had the highest returns last month?
- Show me our top 5 best-selling product categories this year
- Monthly revenue trend for the last 12 months
- Who are our top 10 customers by total spend?

## Design decisions
- **Why AST validation, not regex?** Regex/keyword blocklists miss comments, stacked statements and CTE tricks and wrongly block harmless string literals. Parsing the SQL is both safer and more precise.
- **Why retry only on DB errors?** Safety violations are refused outright, never "fixed"; only recoverable errors (bad column, syntax) go back to the model.
- **Why a provider-agnostic `LLM` protocol?** Makes the engine testable offline and lets you swap models.

## Limitations & future work
- SQLite only out of the box; add Postgres/MySQL connectors.
- No row-level permissions/PII masking yet.
- Add a query cache, multi-turn follow-ups ("now break that down by month") using chat history, and an evaluation set of question → expected-SQL pairs to measure accuracy.

## Tech stack
Python · Claude API · SQLite · sqlglot · pandas · Plotly · Streamlit · pytest
