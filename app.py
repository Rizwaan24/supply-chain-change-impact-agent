"""Streamlit front end. Run: streamlit run app.py"""
import asyncio
import json

import streamlit as st

from agent import ask

st.set_page_config(page_title="Supply Chain Change Impact Agent", layout="wide")
st.title("Supply Chain Change Impact Agent")
st.caption("Independent portfolio project. All data is synthetic. Answers come only from the knowledge graph via MCP tools.")

EXAMPLES = [
    "If Cobalt Metals stops delivering, which open customer orders are at risk?",
    "We are changing component CMP-0012. What products, factories and orders are affected?",
    "Which components are single-source?",
    "What are the alternative suppliers for CMP-0005?",
    "Which open orders depend on SUP-999?",
]

if "history" not in st.session_state:
    st.session_state.history = []

with st.sidebar:
    st.subheader("Try asking")
    for example in EXAMPLES:
        if st.button(example, use_container_width=True):
            st.session_state.pending = example
    if st.button("Clear conversation"):
        st.session_state.history = []


def show_trace(trace):
    with st.expander(f"Graph evidence: {len(trace)} tool call(s)"):
        for step in trace:
            st.markdown(f"**{step['tool']}** `{json.dumps(step['args'])}`")
            try:
                st.json(json.loads(step["result"]), expanded=False)
            except (json.JSONDecodeError, TypeError):
                st.code(step["result"])


for turn in st.session_state.history:
    st.chat_message("user").write(turn["question"])
    with st.chat_message("assistant"):
        st.markdown(turn["answer"])
        show_trace(turn["trace"])

question = st.chat_input("Ask about a supplier, component, product or order") or st.session_state.pop("pending", None)
if question:
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        with st.spinner("Querying the knowledge graph..."):
            try:
                result = asyncio.run(ask(question))
            except Exception as exc:
                result = {"answer": f"Something went wrong: {exc}", "trace": []}
        st.markdown(result["answer"])
        show_trace(result["trace"])
    st.session_state.history.append({"question": question, **result})
