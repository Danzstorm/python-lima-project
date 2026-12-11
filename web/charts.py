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


def year_bars(data):
    counts = data["time_lima"].dt.year.value_counts().sort_index()
    hover = "%{x}: %{y} sismos<extra></extra>"
    figure = go.Figure(go.Bar(x=counts.index, y=counts.values, hovertemplate=hover))
    return figure.update_layout(height=140)
