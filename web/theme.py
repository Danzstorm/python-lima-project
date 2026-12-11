"""Colours and chart style. The rest of the theme is in .streamlit/config.toml."""

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

STONE = "#efeae1"
LAND = "#ddd4c5"
PAPER = "#f7f3ec"
BASALT = "#1e1b18"
ASH = "#5f574e"

pio.templates["sismos"] = go.layout.Template(
    layout={
        "font": {"family": "Source Sans, sans-serif", "size": 13, "color": BASALT},
        "paper_bgcolor": STONE,
        "plot_bgcolor": STONE,
        "colorway": [BASALT],
        "separators": ". ",  # 12 079.5
        "margin": {"l": 0, "r": 0, "t": 8, "b": 0},
        "dragmode": False,
        "hoverlabel": {"bgcolor": BASALT, "font": {"color": PAPER}},
        "xaxis": {"showgrid": False, "automargin": True, "color": ASH},
        "yaxis": {"gridcolor": LAND, "zeroline": False, "automargin": True, "color": ASH},
    }
)
pio.templates.default = "sismos"

CSS = f"""
<style>
[data-testid="stMainBlockContainer"] {{ padding: 1.5rem 2rem 1rem; }}
[data-testid="stCaptionContainer"] {{ color: {ASH}; opacity: 1; }}
</style>
"""


def apply_theme():
    st.html(CSS)


def show_figure(figure, key=None):
    st.plotly_chart(figure, theme=None, key=key, config={"displayModeBar": False})
