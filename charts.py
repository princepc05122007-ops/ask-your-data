"""Step 5: turn a result DataFrame + the LLM's chart suggestion into a Plotly figure."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
from pandas.api.types import is_numeric_dtype

MAX_PIE_SLICES = 8


def _first_numeric(df: pd.DataFrame, exclude: str | None = None) -> str | None:
    for c in df.columns:
        if c != exclude and is_numeric_dtype(df[c]):
            return c
    return None


def resolve_chart(df: pd.DataFrame, spec: dict) -> dict:
    """Validate the model's suggestion against the real columns; fall back sensibly."""
    kind = (spec.get("chart") or "table").lower()
    if df.empty or len(df.columns) < 2 or kind == "table":
        return {"kind": "table"}
    x, y = spec.get("x"), spec.get("y")
    if x not in df.columns:
        x = df.columns[0]
    if y not in df.columns or not is_numeric_dtype(df[y]):
        y = _first_numeric(df, exclude=x)
    if y is None:
        return {"kind": "table"}
    if kind == "pie" and len(df) > MAX_PIE_SLICES:
        kind = "bar"
    if kind == "scatter" and not is_numeric_dtype(df[x]):
        kind = "bar"
    if kind not in {"bar", "line", "pie", "scatter"}:
        kind = "bar"
    return {"kind": kind, "x": x, "y": y, "title": spec.get("title") or ""}


def build_figure(df: pd.DataFrame, spec: dict):
    """Return a Plotly figure, or None when the result is best shown as a table."""
    r = resolve_chart(df, spec)
    if r["kind"] == "table":
        return None
    kind, x, y, title = r["kind"], r["x"], r["y"], r["title"]
    if kind == "bar":
        fig = px.bar(df, x=x, y=y, title=title)
    elif kind == "line":
        fig = px.line(df, x=x, y=y, title=title, markers=True)
    elif kind == "pie":
        fig = px.pie(df, names=x, values=y, title=title)
    else:
        fig = px.scatter(df, x=x, y=y, title=title)
    fig.update_layout(template="plotly_white", margin=dict(l=20, r=20, t=60, b=20))
    return fig
