"""Step 4a: the safety lock. Only a single, read-only SELECT is ever allowed.

Validation is AST-based (sqlglot), not regex-based, so tricks like comments,
stacked statements (`SELECT 1; DROP TABLE x`) or CTEs hiding a write are caught.
Defence in depth: the executor additionally opens SQLite in read-only mode.
"""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


class UnsafeSQLError(ValueError):
    """Raised when a query is not a single read-only SELECT."""


_FORBIDDEN = (
    exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter,
    exp.Merge, exp.Command, exp.Pragma, exp.Attach, exp.TruncateTable,
    exp.Transaction, exp.Commit, exp.Rollback, exp.Set, exp.Use,
)


def validate_readonly(sql: str, dialect: str = "sqlite") -> str:
    """Return the cleaned SQL if safe, otherwise raise UnsafeSQLError."""
    if not sql or not sql.strip():
        raise UnsafeSQLError("Empty query.")
    try:
        statements = [s for s in sqlglot.parse(sql, read=dialect) if s is not None]
    except ParseError:
        # Syntax errors propagate (they are not a safety problem); the engine
        # feeds them back to the model through the auto-fix loop.
        raise
    if len(statements) != 1:
        raise UnsafeSQLError("Only a single SQL statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery, exp.With)):
        raise UnsafeSQLError(f"Only SELECT queries are allowed (got {type(tree).__name__}).")
    for node in tree.walk():
        if isinstance(node, _FORBIDDEN):
            raise UnsafeSQLError(f"Forbidden operation: {type(node).__name__}.")
    return sql.strip().rstrip(";")
