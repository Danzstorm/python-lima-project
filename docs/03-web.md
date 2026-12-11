# 03. El panel de datos

**Objetivo:** una página con filtros, cifras, un mapa y un gráfico. Todavía sin IA.

## Concepto

Streamlit convierte un archivo de Python en una página web. Tiene una regla: **ejecuta todo, de arriba abajo, cada vez que mueves un control**. Por eso guardamos los datos en caché; sin ella, leeríamos la base en cada movimiento.

Separamos el trabajo en tres archivos dentro de la carpeta `web`:

| Archivo | Pregunta que responde |
|---|---|
| `theme.py` | ¿Cómo se ve? |
| `charts.py` | ¿Cómo se dibuja cada gráfico? |
| `dashboard.py` | ¿Qué se muestra y con qué filtros? |

## Preparación

1. Instala:

   ```text
   uv add streamlit plotly pandas
   ```

2. Crea la carpeta `web`.

3. Copia del proyecto terminado estas tres carpetas, en la misma ubicación:

   | Carpeta | Qué contiene |
   |---|---|
   | `.streamlit` | Los colores y las letras de la página |
   | `static` | La tipografía y el icono |
   | `data/map` | El contorno de los países, para dibujar el mapa sin internet |

   > `.streamlit` empieza con un punto: en macOS y Linux está oculta. Muéstrala con `Cmd + Shift + .` o `Ctrl + H`.

## Construcción: `web/theme.py`

**1. El estilo.** Casi todo el diseño está en `.streamlit/config.toml`; aquí va lo que ese archivo no puede hacer.

📋 Pegar en `web/theme.py`:

```python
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
```

## Construcción: `web/charts.py`

Cada función recibe datos y devuelve una figura. Ninguna sabe nada de filtros ni de Streamlit.

**2. El mapa.** Dibuja primero los países y después un punto por sismo: más grande, mayor magnitud; más oscuro, más profundo.

📋 Pegar en `web/charts.py`:

```python
"""The two charts of the data panel: each function receives data and returns a figure."""

import json
from pathlib import Path

import plotly.graph_objects as go

from web.theme import LAND, PAPER

OUTLINES = Path(__file__).parent.parent / "data" / "map" / "outlines.json"
LABELS = {"PERÚ": (-73.6, -3.3), "BRASIL": (-67, -6), "Océano Pacífico": (-84, -12)}

# The deeper the earthquake, the darker the dot.
DEPTHS = {
    "shallow": ("Superficial", "#d4572f"),
    "intermediate": ("Intermedio", "#8f2c20"),
    "deep": ("Profundo", "#35201d"),
}
HOVER = (
    "<b>Magnitud %{customdata[0]:.1f}</b><br>%{customdata[1]}<br>"
    "%{customdata[2]|%d/%m/%Y, %H:%M} (Lima)<br>%{customdata[3]:.0f} km de profundidad"
    "<extra></extra>"
)


def add_land(figure):
    """Draw the countries from a local file, so the map works without internet."""
    shapes = json.loads(OUTLINES.read_text(encoding="utf-8"))
    for name, color in [("land", LAND), ("peru", PAPER)]:
        for polygon in shapes[name]:
            x, y = zip(*polygon)
            figure.add_scatter(
                x=x, y=y, mode="lines", fill="toself", fillcolor=color,
                line={"color": "#b9ac98", "width": 1}, hoverinfo="skip", showlegend=False,
            )


def quake_map(data):
    figure = go.Figure()
    add_land(figure)
    for depth, (label, color) in DEPTHS.items():
        part = data[data["depth_class"] == depth]
        figure.add_scattergl(
            x=part["longitude"], y=part["latitude"], mode="markers", name=label,
            marker={"size": 2 * 1.65 ** (part["magnitude"] - 4), "color": color,
                    "opacity": 0.6, "line": {"width": 0}},
            customdata=part[["magnitude", "place", "time_lima", "depth_km"]], hovertemplate=HOVER,
        )
    for text, (lon, lat) in LABELS.items():
        figure.add_annotation(x=lon, y=lat, text=text, showarrow=False, font_size=11)
    figure.update_xaxes(visible=False, range=[-87, -65])
    figure.update_yaxes(visible=False, range=[-20.5, 1.5], scaleanchor="x")
    legend = {"title": {"text": "Profundidad", "font_size": 13}, "x": 0, "y": 0, "itemsizing": "constant"}
    return figure.update_layout(height=300, legend=legend)
```

**3. Las barras.** `value_counts` cuenta cuántos sismos hubo en cada año.

✍️ Escribir en `web/charts.py`:

```python
def year_bars(data):
    counts = data["time_lima"].dt.year.value_counts().sort_index()
    hover = "%{x}: %{y} sismos<extra></extra>"
    figure = go.Figure(go.Bar(x=counts.index, y=counts.values, hovertemplate=hover))
    return figure.update_layout(height=140)
```

## Construcción: `web/dashboard.py`

**4. Importaciones.** El código está en inglés; lo que ve el usuario, en español.

✍️ Escribir en `web/dashboard.py`:

```python
"""The data panel: two filters, three figures, a map and a chart."""

import streamlit as st

from pipeline.database import DB_PATH
from pipeline.query import connect
from web.charts import quake_map, year_bars
from web.theme import show_figure
```

**5. Cargar con caché.** La fecha del archivo es la clave: si la base cambia, la caché se renueva.

✍️ Escribir en `web/dashboard.py`:

```python
@st.cache_data(show_spinner="Cargando sismos...")
def load_data(modified_at):  # a new database file has a new date, so the cache refreshes
    with connect() as con:
        return con.execute("SELECT * FROM earthquakes ORDER BY time_lima").df()
```

```text
uv run python -c "from web.dashboard import load_data; print(load_data(0)['place'].tail())"
```

Deben salir cinco lugares. Ignora las advertencias `missing ScriptRunContext`: aparecen por usar Streamlit fuera del navegador.

**6. Los filtros.** Cada control devuelve su valor. Al final quedan solo las filas que cumplen las dos condiciones.

✍️ Escribir en `web/dashboard.py`:

```python
def show_filters(data):
    years = data["time_lima"].dt.year
    first, last = int(years.min()), int(years.max())
    left, right = st.columns(2)
    start, end = left.slider("Años", first, last, (first, last))
    magnitude = right.slider("Magnitud mínima", 4.0, 8.0, 4.5, step=0.5, format="%.1f")
    return data[years.between(start, end) & (data["magnitude"] >= magnitude)]
```

**7. Las cifras.** `idxmax` busca la fila de mayor magnitud. La última fila es la más reciente, porque la consulta ordena por fecha.

✍️ Escribir en `web/dashboard.py`:

```python
def show_numbers(data):
    strongest = data.loc[data["magnitude"].idxmax()]
    latest = data.iloc[-1]
    with st.container(horizontal=True):
        st.metric("Sismos", f"{len(data):,}".replace(",", "\u00a0"))
        st.metric("El más fuerte", f"{strongest['magnitude']:.1f} en {strongest['time_lima']:%Y}")
        st.metric("El más reciente", f"{latest['magnitude']:.1f} el {latest['time_lima']:%d/%m/%Y}")
```

**8. Armar el panel.** Primero, los dos casos en que no hay nada que mostrar.

✍️ Escribir en `web/dashboard.py`:

```python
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
```

**9. La página.**

✍️ Escribir en `app.py`:

<!-- provisional -->
```python
"""Entry point: uv run streamlit run app.py"""

import streamlit as st

from web.dashboard import show_dashboard
from web.theme import apply_theme

st.set_page_config(page_title="Agente sísmico", page_icon="static/icon.svg", layout="wide")
apply_theme()
st.title("Agente sísmico", anchor=False)
st.caption("Sismos en Perú y alrededores")

show_dashboard()
```

## Punto de control

```text
uv run streamlit run app.py
```

Abre <http://localhost:8501>.

1. Mueve **Magnitud mínima** a 7: cambian las cifras, el mapa y las barras.
2. Recorre el mapa de la costa hacia el este: los puntos se oscurecen. Es la **placa de Nazca hundiéndose bajo Sudamérica**.
3. Abre `.streamlit/config.toml`, cambia `backgroundColor`, guarda y recarga. Después, deshaz el cambio.

Detén con `Ctrl + C`.

## Si algo falla

| Síntoma | Solución |
|---|---|
| La terminal pide un correo | Es opcional: pulsa Enter |
| «Falta la base de datos» | Ejecuta `uv run python -m pipeline.database` |
| `No such file ... outlines.json` | Falta copiar la carpeta `data/map` |
| El fondo es blanco | Falta `.streamlit`, o no ejecutaste desde la carpeta del proyecto |
| `Port 8501 is not available` | Añade `--server.port 8502` al comando |

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| Qué mostrar, qué advertir y los filtros | Colores, márgenes y detalles de Plotly |

Instrucción para pegar:

```text
Tengo un DataFrame de pandas con las columnas time_lima (fecha), magnitude, depth_km y
depth_class. Escribe una función depth_histogram(data) que devuelva una figura de Plotly
(graph_objects) con un histograma de depth_km. Ejes en español y con unidades. No fijes
colores de fondo ni tipografías: ya tengo una plantilla. Sin bibliotecas nuevas.
Explica cada parámetro.
```

Cómo revisar la respuesta:

- [ ] Las columnas existen en mis datos.
- [ ] Cambio los filtros y el gráfico cambia.
- [ ] Los ejes dicen qué miden y en qué unidad.

## Explícalo con tus palabras

1. ¿Por qué `charts.py` no sabe nada de los filtros?
2. Hay más barras altas en los años recientes. ¿Tiembla más que antes?

## Ejercicio

En `year_bars`, cambia `dt.year` por `dt.month`. ¿Existe una «temporada de sismos»? Después, devuélvelo.

Siguiente: [04. El agente](04-agente.md)
