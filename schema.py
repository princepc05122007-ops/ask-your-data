"""Step 1: build the "map" of the database that is handed to the LLM."""
from __future__ import annotations

import sqlite3


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def describe_schema(con: sqlite3.Connection, sample_rows: int = 3) -> str:
    """Return a compact text description: tables, columns, keys and sample rows."""
    cur = con.cursor()
    tables = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    parts: list[str] = []
    for t in tables:
        cols = cur.execute(f"PRAGMA table_info({_quote(t)})").fetchall()
        fks = {r[3]: f"{r[2]}.{r[4]}" for r in cur.execute(f"PRAGMA foreign_key_list({_quote(t)})")}
        col_lines = []
        for _cid, name, ctype, notnull, _default, pk in cols:
            flags = []
            if pk:
                flags.append("PK")
            if name in fks:
                flags.append(f"FK -> {fks[name]}")
            suffix = f"  [{', '.join(flags)}]" if flags else ""
            col_lines.append(f"    {name} {ctype or 'TEXT'}{suffix}")
        block = f"TABLE {t} (\n" + "\n".join(col_lines) + "\n)"
        if sample_rows:
            names = [c[1] for c in cols]
            rows = cur.execute(f"SELECT * FROM {_quote(t)} LIMIT {int(sample_rows)}").fetchall()
            sample = "\n".join("    " + " | ".join(str(v) for v in row) for row in rows)
            block += f"\n  Sample rows ({' | '.join(names)}):\n{sample}"
        parts.append(block)
    return "\n\n".join(parts)
