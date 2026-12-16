import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from make_sample_db import build  # noqa: E402

from ask_your_data.charts import resolve_chart  # noqa: E402
from ask_your_data.engine import QueryEngine  # noqa: E402
from ask_your_data.llm import parse_llm_json  # noqa: E402
from ask_your_data.schema import describe_schema  # noqa: E402


class ScriptedLLM:
    """Deterministic stand-in for the model: returns canned replies in order."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, messages):
        self.calls.append(messages)
        return self.replies.pop(0)


def reply(sql, chart="bar", x="city", y="n"):
    return json.dumps({"sql": sql, "chart": chart, "x": x, "y": y, "title": "t"})


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "shop.db"
    build(path, seed=1, n_customers=50, n_orders=300)
    return path


def test_schema_contains_tables_keys_and_samples(db):
    with sqlite3.connect(db) as con:
        text = describe_schema(con)
    for token in ["TABLE customers", "TABLE order_items", "FK -> orders.order_id", "Sample rows"]:
        assert token in text


def test_happy_path(db):
    llm = ScriptedLLM([reply("SELECT city, COUNT(*) AS n FROM customers GROUP BY city")])
    res = QueryEngine(db, llm).ask("customers per city?")
    assert res.ok and res.retries == 0 and len(res.df) > 0


def test_auto_fix_loop_recovers_from_bad_column(db):
    llm = ScriptedLLM([
        reply("SELECT town, COUNT(*) AS n FROM customers GROUP BY town"),   # wrong column
        reply("SELECT city, COUNT(*) AS n FROM customers GROUP BY city"),   # fixed
    ])
    res = QueryEngine(db, llm).ask("customers per city?")
    assert res.ok and res.retries == 1
    assert "no such column" in res.attempts[0].error.lower()
    # the DB error was handed back to the model
    assert "no such column" in llm.calls[1][-1]["content"].lower()


def test_gives_up_after_max_retries(db):
    bad = reply("SELECT nope FROM customers")
    llm = ScriptedLLM([bad, bad, bad])
    res = QueryEngine(db, llm, max_retries=2).ask("q")
    assert not res.ok and len(res.attempts) == 3


def test_destructive_sql_is_blocked_and_never_retried(db):
    llm = ScriptedLLM([reply("DROP TABLE customers")])
    res = QueryEngine(db, llm).ask("delete everything")
    assert not res.ok and "safety" in res.error.lower() and len(res.attempts) == 1
    with sqlite3.connect(db) as con:  # table still there
        assert con.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 50


def test_database_is_opened_read_only(db):
    engine = QueryEngine(db, ScriptedLLM([]))
    with engine._connect() as con, pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM customers")


def test_parse_llm_json_handles_code_fences():
    out = parse_llm_json('Here you go:\n```json\n{"sql": "SELECT 1", "chart": "table"}\n```')
    assert out["sql"] == "SELECT 1"
    with pytest.raises(ValueError):
        parse_llm_json("no json here")


def test_chart_fallbacks(db):
    import pandas as pd

    df = pd.DataFrame({"city": list("abcdefghij"), "n": range(10)})
    assert resolve_chart(df, {"chart": "pie", "x": "city", "y": "n"})["kind"] == "bar"      # too many slices
    assert resolve_chart(df, {"chart": "bar", "x": "bogus", "y": "n"})["x"] == "city"        # bad column
    assert resolve_chart(df[["city"]], {"chart": "bar"})["kind"] == "table"                  # nothing to plot
