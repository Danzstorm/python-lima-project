"""The data panel: two filters, three figures, a map and a chart."""

import streamlit as st

from pipeline.database import DB_PATH
from pipeline.query import connect
from web.charts import quake_map, year_bars
from web.theme import show_figure


@st.cache_data(show_spinner="Cargando sismos...")
def load_data(modified_at):  # a new database file has a new date, so the cache refreshes
    with connect() as con:
        return con.execute("SELECT * FROM earthquakes ORDER BY time_lima").df()


def show_filters(data):
    years = data["time_lima"].dt.year
    first, last = int(years.min()), int(years.max())
    left, right = st.columns(2)
    start, end = left.slider("Años", first, last, (first, last))
    magnitude = right.slider("Magnitud mínima", 4.0, 8.0, 4.5, step=0.5, format="%.1f")
    return data[years.between(start, end) & (data["magnitude"] >= magnitude)]


def show_numbers(data):
    strongest = data.loc[data["magnitude"].idxmax()]
    latest = data.iloc[-1]
    with st.container(horizontal=True):
        st.metric("Sismos", f"{len(data):,}".replace(",", "\u00a0"))
        st.metric("El más fuerte", f"{strongest['magnitude']:.1f} en {strongest['time_lima']:%Y}")
        st.metric("El más reciente", f"{latest['magnitude']:.1f} el {latest['time_lima']:%d/%m/%Y}")


def show_dashboard():
    if not DB_PATH.exists():
        st.error("Falta la base de datos. Ejecuta: uv run python -m pipeline.database")
        return
    data = show_filters(load_data(DB_PATH.stat().st_mtime))
    if data.empty:
        st.info("Ningún sismo cumple con esos filtros.")
        return
    show_numbers(data)
    show_figure(quake_map(data))
    st.markdown("Sismos por año")
    show_figure(year_bars(data))
    st.caption(
        "Fuente: USGS, magnitud 4 o más. Los años antiguos están incompletos: más barras no "
        "significa que tiemble más. Emergencias: [IGP](https://ultimosismo.igp.gob.pe/)."
    )
