"""Streamlit chat UI.  Run:  streamlit run app.py"""
from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from ask_your_data.charts import build_figure
from ask_your_data.engine import QueryEngine
from ask_your_data.llm import AnthropicLLM

DB_PATH = os.environ.get("ASK_YOUR_DATA_DB", "data/shop.db")
EXAMPLES = [
    "Which city had the highest returns last month?",
    "Show me our top 5 best-selling product categories this year",
    "Monthly revenue trend for the last 12 months",
    "Who are our top 10 customers by total spend?",
]

st.set_page_config(page_title="Ask Your Data", page_icon="💬", layout="wide")
st.title("💬 Ask Your Data")
st.caption("Chat with your database in plain English. Read-only, with an automatic SQL safety check and self-repair.")

if not Path(DB_PATH).exists():
    st.error(f"Database not found at `{DB_PATH}`. Run `python scripts/make_sample_db.py` first.")
    st.stop()
if not os.environ.get("ANTHROPIC_API_KEY"):
    st.error("Set the `ANTHROPIC_API_KEY` environment variable (see `.env.example`).")
    st.stop()


@st.cache_resource
def get_engine() -> QueryEngine:
    return QueryEngine(DB_PATH, AnthropicLLM())


engine = get_engine()

with st.sidebar:
    st.subheader("Try asking")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            st.session_state["pending"] = ex
    with st.expander("Database schema the AI sees"):
        st.code(engine.schema_text, language="text")

if "log" not in st.session_state:
    st.session_state.log = []


def render(res):
    if not res.ok:
        st.error(res.error)
        return
    if res.retries:
        st.info(f"Self-corrected after {res.retries} failed attempt(s).")
    fig = build_figure(res.df, res.chart)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(res.df, use_container_width=True)
    with st.expander("Show SQL"):
        st.code(res.sql, language="sql")
    st.caption(f"{len(res.df)} rows · {res.seconds:.1f}s")


for q, res in st.session_state.log:
    with st.chat_message("user"):
        st.write(q)
    with st.chat_message("assistant"):
        render(res)

question = st.chat_input("Ask a question about your data…") or st.session_state.pop("pending", None)
if question:
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            res = engine.ask(question)
        render(res)
    st.session_state.log.append((question, res))
