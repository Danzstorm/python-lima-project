"""Entry point: uv run streamlit run app.py"""

import streamlit as st

from web.chat import show_chat
from web.dashboard import show_dashboard
from web.theme import apply_theme

st.set_page_config(page_title="Agente sísmico", page_icon="static/icon.svg", layout="wide")
apply_theme()
st.title("Agente sísmico", anchor=False)
st.caption("Sismos en Perú y alrededores")

chat_column, data_column = st.columns([45, 55], gap="large")
with data_column:  # first, so the data does not wait for the agent
    show_dashboard()
with chat_column:
    show_chat()
