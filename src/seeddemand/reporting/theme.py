from __future__ import annotations
from typing import Any
import plotly.graph_objects as go
import plotly.io as pio

MARROM_ESCURO = "#4A3728"
MARROM_MEDIO = "#8B6F47"
MARROM_CLARO = "#C9AE87"
SEPIA = "#A68A64"
VERDE_OLIVA = "#6E7B4B"
TIJOLO = "#A3522F"
AZUL_ARDOSIA = "#5F7A8A"
MOSTARDA = "#C4903D"
CINZA_PEDRA = "#B4A896"
PAPEL = "#FDFAF4"
FUNDO_PLOT = "#F4EADB"
TINTA = "#3B2F26"
TINTA_SUAVE = "#6B5B4C"
SERIF = "Georgia, 'Times New Roman', serif"
COLORWAY: tuple[str, ...] = (MARROM_MEDIO, VERDE_OLIVA, TIJOLO, AZUL_ARDOSIA, MOSTARDA, SEPIA)
COR_OBSERVADO = MARROM_ESCURO
COR_PREVISAO = MOSTARDA
COR_INTERVALO = "rgba(139, 111, 71, 0.22)"
COR_FAVORAVEL = VERDE_OLIVA
COR_DESFAVORAVEL = TIJOLO
COR_NEUTRA = CINZA_PEDRA
TEMPLATE_NAME = "seeddemand"

ROTULO_BARRA: dict = {
    "textposition": "inside",
    "insidetextanchor": "start",
    "constraintext": "inside",
    "textfont": {"color": PAPEL, "size": 12},
    "cliponaxis": True,
}


def register_template(name: str = TEMPLATE_NAME, set_default: bool = True) -> str:
    template = pio.templates["plotly_white"].to_plotly_json()
    template.setdefault("layout", {}).update(
        {
            "font": {"family": SERIF, "size": 13, "color": TINTA},
            "title": {"font": {"size": 17, "color": TINTA}, "x": 0.0, "xanchor": "left"},
            "plot_bgcolor": FUNDO_PLOT,
            "paper_bgcolor": PAPEL,
            "colorway": list(COLORWAY),
            "xaxis": {
                "gridcolor": PAPEL,
                "linecolor": SEPIA,
                "zeroline": False,
                "tickfont": {"color": TINTA_SUAVE},
            },
            "yaxis": {
                "gridcolor": PAPEL,
                "linecolor": SEPIA,
                "zeroline": False,
                "tickfont": {"color": TINTA_SUAVE},
            },
            "legend": {"bgcolor": "rgba(253,250,244,0.80)", "borderwidth": 0},
            "margin": {"l": 70, "r": 30, "t": 60, "b": 55},
            "separators": ",.",
        }
    )
    pio.templates[name] = go.layout.Template(template)
    if set_default:
        pio.templates.default = name
    return name


def layout(title: str, yaxis_title: str = "", xaxis_title: str = "", **overrides: Any) -> dict:
    base: dict[str, Any] = {"template": TEMPLATE_NAME, "title": {"text": title}, "height": 400}
    if yaxis_title:
        base["yaxis_title"] = yaxis_title
    if xaxis_title:
        base["xaxis_title"] = xaxis_title
    base.update(overrides)
    return base
