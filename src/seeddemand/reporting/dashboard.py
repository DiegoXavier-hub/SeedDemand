from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from seeddemand.config import NCM_VEGETABLE_SEEDS, OUTPUTS_DIR, REPO_ROOT
from seeddemand.data import load_comexstat
from seeddemand.features import monthly_series

AZUL, LARANJA, VERDE, CINZA = "#1f4e79", "#b3541e", "#2a7f62", "#9db0ce"
_LAYOUT = {
    "template": "plotly_white",
    "margin": {"l": 50, "r": 20, "t": 50, "b": 40},
    "font": {"family": "Segoe UI, Arial", "size": 12},
    "height": 380,
}


def _fig_previsao(y: pd.Series, previsao: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_scatter(x=y.index, y=y / 1e6, name="observado", line={"color": AZUL, "width": 1.4})
    fig.add_scatter(
        x=previsao.index,
        y=previsao["yhat_upper"] / 1e6,
        name="intervalo 80%",
        line={"width": 0},
        showlegend=False,
    )
    fig.add_scatter(
        x=previsao.index,
        y=previsao["yhat_lower"] / 1e6,
        fill="tonexty",
        fillcolor="rgba(179, 84, 30, 0.18)",
        line={"width": 0},
        name="intervalo 80%",
    )
    fig.add_scatter(
        x=previsao.index,
        y=previsao["yhat"] / 1e6,
        name="previsão 2025",
        line={"color": LARANJA, "width": 2.4},
    )
    fig.update_layout(
        title="Exportação de sementes de hortaliças — histórico e previsão 12 meses",
        yaxis_title="US$ mi/mês",
        **_LAYOUT,
    )
    return fig


def _fig_backtest(metricas: pd.DataFrame) -> go.Figure:
    ordered = metricas.sort_values("MASE", ascending=True)
    colors = [VERDE if v == ordered["MASE"].min() else CINZA for v in ordered["MASE"]]
    fig = go.Figure(
        go.Bar(x=ordered["MASE"], y=ordered.index, orientation="h", marker_color=colors)
    )
    fig.add_vline(x=1.0, line_dash="dash", line_color="black")
    fig.update_layout(
        title="Backtest rolling-origin (19 origens × h6) — MASE por modelo",
        xaxis_title="MASE (linha = naïve sazonal in-sample)",
        **_LAYOUT,
    )
    return fig


def _fig_mercados(previsao_mercados: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for pais, bloco in previsao_mercados.groupby("pais"):
        fig.add_scatter(
            x=bloco["date"], y=bloco["yhat"] / 1e3, mode="lines+markers", name=str(pais)
        )
    fig.update_layout(
        title="Previsão 2025 por mercado (SARIMA por série)",
        yaxis_title="US$ mil/mês",
        **_LAYOUT,
    )
    return fig


def _fig_alocacao(cenarios: pd.DataFrame) -> go.Figure:
    base = cenarios[cenarios["cenario"] == "base"]
    seca = cenarios[cenarios["cenario"] != "base"]
    por_mercado = pd.DataFrame(
        {
            "base": base.groupby("market")["kg"].sum(),
            "seca UDI −40%": seca.groupby("market")["kg"].sum(),
        }
    ).fillna(0)
    fig = go.Figure()
    fig.add_bar(x=por_mercado.index, y=por_mercado["base"] / 1e3, name="base", marker_color=VERDE)
    fig.add_bar(
        x=por_mercado.index,
        y=por_mercado["seca UDI −40%"] / 1e3,
        name="seca UDI −40%",
        marker_color=LARANJA,
    )
    fig.update_layout(
        title="Alocação ótima por mercado — base vs. choque de oferta",
        yaxis_title="toneladas atendidas",
        barmode="group",
        **_LAYOUT,
    )
    return fig


def _kpi_cards(contexto: dict[str, str]) -> str:
    cards = "".join(
        f'<div class="card"><div class="valor">{valor}</div>'
        f'<div class="rotulo">{rotulo}</div></div>'
        for rotulo, valor in contexto.items()
    )
    return f'<div class="cards">{cards}</div>'


def build_dashboard(outputs_dir: Path = OUTPUTS_DIR, destino: Path | None = None) -> Path:
    destino = destino or REPO_ROOT / "dashboard" / "index.html"
    destino.parent.mkdir(exist_ok=True)

    y = monthly_series(load_comexstat(), product_code=NCM_VEGETABLE_SEEDS)
    previsao = pd.read_csv(outputs_dir / "previsao_total_12m.csv", index_col=0, parse_dates=True)
    metricas = pd.read_csv(outputs_dir / "backtest_metricas.csv", index_col=0)
    mercados = pd.read_csv(outputs_dir / "previsao_mercados_12m.csv", parse_dates=["date"])
    cenarios = pd.read_csv(outputs_dir / "alocacao_cenarios.csv")
    custos = pd.read_csv(outputs_dir / "alocacao_custos.csv").set_index("cenario")

    custo = custos["custo_total_usd"]
    economia = 1 - custo["otimo_base"] / custo["proporcional"]
    impacto_seca = (custo["otimo_seca"] - custo["otimo_base"]) / 1e6
    kpis = {
        "Previsão 2025 (total)": f"US$ {previsao['yhat'].sum() / 1e6:,.1f} mi",
        "Campeão do backtest": f"{metricas['MASE'].idxmin()} · MASE {metricas['MASE'].min():.2f}",
        "Economia da alocação ótima": f"{economia:.1%} vs. regra proporcional",
        "Custo do cenário de seca": f"+US$ {impacto_seca:,.2f} mi",
        "Status de drift do alvo": "ALERTA (PSI 1,15 · KS p=0,002)",
    }

    figuras = [
        _fig_previsao(y, previsao),
        _fig_backtest(metricas),
        _fig_mercados(mercados),
        _fig_alocacao(cenarios),
    ]
    fragmentos = [
        fig.to_html(full_html=False, include_plotlyjs="inline" if i == 0 else False)
        for i, fig in enumerate(figuras)
    ]

    gerado_em = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>SeedDemand — Painel de Demanda e Alocação</title>
<style>
 body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0;
        background: #f4f6f8; color: #1c2733; }}
 header {{ background: {AZUL}; color: #fff; padding: 18px 32px; }}
 header h1 {{ margin: 0; font-size: 22px; }}
 header p {{ margin: 4px 0 0; opacity: .85; font-size: 13px; }}
 main {{ max-width: 1200px; margin: 0 auto; padding: 24px 16px 48px; }}
 .cards {{ display: grid; gap: 14px; margin-bottom: 22px;
          grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }}
 .card {{ background: #fff; border-radius: 10px; padding: 16px 18px;
         box-shadow: 0 1px 4px rgba(16,42,67,.10); }}
 .card .valor {{ font-size: 19px; font-weight: 600; color: {AZUL}; }}
 .card .rotulo {{ font-size: 12px; color: #5c6b7a; margin-top: 4px; }}
 .painel {{ background: #fff; border-radius: 10px; padding: 10px;
           margin-bottom: 20px; box-shadow: 0 1px 4px rgba(16,42,67,.10); }}
 footer {{ text-align: center; font-size: 12px; color: #5c6b7a; padding-bottom: 24px; }}
</style></head>
<body>
<header>
  <h1>SeedDemand — Previsão de Demanda e Alocação de Sementes de Hortaliças</h1>
  <p>NCM 1209.91.00 · dados Comex Stat/UN Comtrade/NASA POWER 2015–2024 · gerado em {gerado_em}</p>
</header>
<main>
{_kpi_cards(kpis)}
{"".join(f'<div class="painel">{frag}</div>' for frag in fragmentos)}
</main>
<footer>Pipeline reprodutível: notebooks 01–05 · <code>scripts/gerar_dashboard.py</code> ·
métricas e premissas documentadas em <code>docs/artigo/</code></footer>
</body></html>"""
    destino.write_text(html, encoding="utf-8")
    return destino
