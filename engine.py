"""The orchestrator: question -> SQL -> safety check -> execute -> auto-fix loop."""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd
import sqlglot.errors

from .llm import LLM, SYSTEM_PROMPT, parse_llm_json
from .safety import UnsafeSQLError, validate_readonly
from .schema import describe_schema

MAX_ROWS = 1000


@dataclass
class Attempt:
    sql: str
    error: str | None = None


@dataclass
class QueryResult:
    question: str
    sql: str = ""
    df: pd.DataFrame = field(default_factory=pd.DataFrame)
    chart: dict = field(default_factory=dict)
    attempts: list[Attempt] = field(default_factory=list)
    error: str | None = None
    seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return self.error is None

    @property
    def retries(self) -> int:
        return max(0, len(self.attempts) - 1)


class QueryEngine:
    def __init__(self, db_path: str | Path, llm: LLM, max_retries: int = 2):
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"Database not found: {self.db_path}")
        self.llm = llm
        self.max_retries = max_retries
        with self._connect() as con:
            self.schema_text = describe_schema(con)

    def _connect(self) -> sqlite3.Connection:
        # Read-only at the database level: a second safety layer beyond the SQL validator.
        return sqlite3.connect(f"file:{self.db_path.resolve()}?mode=ro", uri=True)

    def _execute(self, sql: str) -> pd.DataFrame:
        with self._connect() as con:
            return pd.read_sql_query(sql, con).head(MAX_ROWS)

    def ask(self, question: str, history: list[dict] | None = None) -> QueryResult:
        t0 = time.perf_counter()
        result = QueryResult(question=question)
        system = SYSTEM_PROMPT.format(today=date.today().isoformat()) + "\n\nDATABASE SCHEMA:\n" + self.schema_text
        messages = list(history or []) + [{"role": "user", "content": question}]

        for _ in range(self.max_retries + 1):
            reply, spec = "", {}
            try:
                reply = self.llm.complete(system, messages)
                spec = parse_llm_json(reply)
                sql = validate_readonly(spec["sql"])
            except UnsafeSQLError as e:
                # Never auto-fix a safety violation by running anything: just refuse.
                result.attempts.append(Attempt(spec.get("sql", ""), str(e)))
                result.error = f"Blocked for safety: {e}"
                break
            except (ValueError, sqlglot.errors.ParseError) as e:
                err = f"Could not understand the model reply or SQL: {e}"
                result.attempts.append(Attempt("", err))
                messages += [{"role": "assistant", "content": reply},
                             {"role": "user", "content": f"That failed: {err}\nReturn only the corrected JSON."}]
                result.error = err
                continue

            try:
                df = self._execute(sql)
            except Exception as e:  # DB error -> feed it back to the model (auto-fix loop)
                err = str(e)
                result.attempts.append(Attempt(sql, err))
                result.error = err
                messages += [{"role": "assistant", "content": reply},
                             {"role": "user", "content":
                              f"That query failed with this database error:\n{err}\n"
                              "Fix the SQL and return only the corrected JSON in the same format."}]
                continue

            result.attempts.append(Attempt(sql))
            result.sql, result.df, result.chart, result.error = sql, df, spec, None
            break

        result.seconds = time.perf_counter() - t0
        return result
