from __future__ import annotations
import json
from datetime import UTC, datetime
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from seeddemand.config import NCM_VEGETABLE_SEEDS, OUTPUTS_DIR, REPO_ROOT
from seeddemand.data import load_comexstat
from seeddemand.features import monthly_series
from seeddemand.reporting.theme import (
    COR_DESFAVORAVEL,
    COR_FAVORAVEL,
    COR_INTERVALO,
    COR_NEUTRA,
    COR_OBSERVADO,
    COR_PREVISAO,
    FUNDO_PLOT,
    MARROM_CLARO,
    MARROM_ESCURO,
    PAPEL,
    ROTULO_BARRA,
    SEPIA,
    SERIF,
    TINTA,
    TINTA_SUAVE,
    layout,
    register_template,
)

REQUIRED_ARTEFACTS = (
    "previsao_total_12m.csv",
    "backtest_metricas.csv",
    "backtest_total.csv",
    "previsao_mercados_12m.csv",
    "alocacao_cenarios.csv",
    "alocacao_custos.csv",
    "monitoramento_drift.csv",
)
TARGET_COLUMN = "exportacao_usd"
STATUS_LABEL = {
    "alerta": "ALERTA",
    "atencao": "ATENÇÃO",
    "ok": "ESTÁVEL",
    "indisponivel": "INDISPONÍVEL",
}


class MissingArtefactsError(FileNotFoundError):
    pass


def _require_artefacts(outputs_dir: Path) -> None:
    missing = [name for name in REQUIRED_ARTEFACTS if not (outputs_dir / name).exists()]
    if missing:
        raise MissingArtefactsError(
            f"artefatos ausentes em {outputs_dir}: {missing}. Execute `seeddemand run` antes de gerar o painel."
        )


def load_manifest(outputs_dir: Path) -> dict:
    path = outputs_dir / "run_manifest.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def numero(valor: float, casas: int = 2) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def fig_previsao(y: pd.Series, previsao: pd.DataFrame, modelo: str) -> go.Figure:
    fig = go.Figure()
    fig.add_scatter(
        x=y.index,
        y=y / 1000000.0,
        name="Observado",
        mode="lines",
        line={"color": COR_OBSERVADO, "width": 1.6},
    )
    fig.add_scatter(
        x=previsao.index,
        y=previsao["yhat_upper"] / 1000000.0,
        mode="lines",
        line={"width": 0},
        showlegend=False,
        hoverinfo="skip",
    )
    fig.add_scatter(
        x=previsao.index,
        y=previsao["yhat_lower"] / 1000000.0,
        fill="tonexty",
        fillcolor=COR_INTERVALO,
        mode="lines",
        line={"width": 0},
        name="Intervalo de 80%",
        hoverinfo="skip",
    )
    fig.add_scatter(
        x=previsao.index,
        y=previsao["yhat"] / 1000000.0,
        name=f"Previsão ({modelo})",
        mode="lines+markers",
        marker={"size": 6},
        line={"color": COR_PREVISAO, "width": 2.6},
    )
    fig.update_layout(
        **layout(
            "Exportação de sementes de hortaliças: histórico e previsão de 12 meses",
            yaxis_title="US$ milhões por mês",
            xaxis_title="Mês",
        )
    )
    return fig


def fig_backtest(metricas: pd.DataFrame, n_origens: int, horizonte: int) -> go.Figure:
    ordered = metricas.sort_values("MASE", ascending=False)
    melhor = ordered["MASE"].min()
    cores = [COR_FAVORAVEL if valor == melhor else COR_NEUTRA for valor in ordered["MASE"]]
    fig = go.Figure(
        go.Bar(
            x=ordered["MASE"],
            y=ordered.index,
            orientation="h",
            marker_color=cores,
            text=[numero(valor) for valor in ordered["MASE"]],
            **ROTULO_BARRA,
        )
    )
    fig.add_vline(x=1.0, line_dash="dash", line_color=COR_DESFAVORAVEL)
    fig.update_layout(
        **layout(
            f"Backtest de origem móvel ({n_origens} origens, horizonte de {horizonte} meses)",
            xaxis_title="MASE (a linha tracejada marca o naïve sazonal)",
            margin={"l": 130, "r": 60, "t": 60, "b": 55},
        )
    )
    return fig


def fig_mercados(previsao_mercados: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for pais, bloco in previsao_mercados.groupby("pais"):
        fig.add_scatter(
            x=bloco["date"],
            y=bloco["yhat"] / 1000.0,
            mode="lines+markers",
            name=str(pais),
            marker={"size": 6},
        )
    fig.update_layout(
        **layout(
            "Previsão por mercado de destino", yaxis_title="US$ mil por mês", xaxis_title="Mês"
        )
    )
    return fig


def rotulo_choque(cenarios: pd.DataFrame, manifesto: dict) -> str:
    allocation = manifesto.get("settings", {}).get("allocation", {})
    origem, reducao = (allocation.get("shock_origin"), allocation.get("shock_reduction"))
    if origem and reducao is not None:
        return f"Seca em {origem} (queda de {reducao:.0%})"
    alternativos = [c for c in cenarios["cenario"].unique() if c != "base"]
    return str(alternativos[0]).replace("_", " ") if alternativos else "Cenário alternativo"


def fig_alocacao(cenarios: pd.DataFrame, rotulo: str) -> go.Figure:
    base = cenarios[cenarios["cenario"] == "base"].groupby("market")["kg"].sum()
    choque = cenarios[cenarios["cenario"] != "base"].groupby("market")["kg"].sum()
    por_mercado = (
        pd.DataFrame({"base": base, "choque": choque})
        .fillna(0)
        .sort_values("base", ascending=False)
    )
    fig = go.Figure()
    fig.add_bar(
        x=por_mercado.index,
        y=por_mercado["base"] / 1000.0,
        name="Cenário base",
        marker_color=COR_FAVORAVEL,
    )
    fig.add_bar(
        x=por_mercado.index,
        y=por_mercado["choque"] / 1000.0,
        name=rotulo,
        marker_color=COR_PREVISAO,
    )
    fig.update_layout(
        **layout(
            "Alocação ótima por mercado: cenário base e choque de oferta",
            yaxis_title="Toneladas atendidas",
            xaxis_title="Mercado de destino",
            barmode="group",
        )
    )
    return fig


def fig_drift(drift: pd.DataFrame) -> go.Figure:
    avaliadas = drift.dropna(subset=["psi"]).sort_values("psi")
    cores = [
        COR_DESFAVORAVEL
        if status == "alerta"
        else COR_PREVISAO
        if status == "atencao"
        else COR_FAVORAVEL
        for status in avaliadas["status"]
    ]
    fig = go.Figure(
        go.Bar(
            x=avaliadas["psi"],
            y=avaliadas["coluna"],
            orientation="h",
            marker_color=cores,
            text=[numero(valor) for valor in avaliadas["psi"]],
            **ROTULO_BARRA,
        )
    )
    fig.add_vline(x=0.1, line_dash="dot", line_color=COR_NEUTRA)
    fig.add_vline(x=0.2, line_dash="dash", line_color=COR_DESFAVORAVEL)
    fig.update_layout(
        **layout(
            "Drift das variáveis monitoradas (PSI)",
            xaxis_title="PSI (limiares de atenção em 0,10 e de alerta em 0,20)",
            margin={"l": 140, "r": 60, "t": 60, "b": 55},
        )
    )
    return fig


def drift_kpi(drift: pd.DataFrame) -> str:
    linha = drift.loc[drift["coluna"] == TARGET_COLUMN]
    if linha.empty or pd.isna(linha.iloc[0]["psi"]):
        return "não avaliado nesta execução"
    registro = linha.iloc[0]
    rotulo = STATUS_LABEL.get(str(registro["status"]), str(registro["status"]).upper())
    return f"{rotulo} (PSI {registro['psi']:.2f}, KS p={registro['ks_pvalue']:.3f})".replace(
        ".", ","
    )


def carregar_artefatos(outputs_dir: Path = OUTPUTS_DIR) -> dict:
    _require_artefacts(outputs_dir)
    manifesto = load_manifest(outputs_dir)
    backtest = pd.read_csv(outputs_dir / "backtest_total.csv")
    metricas = pd.read_csv(outputs_dir / "backtest_metricas.csv", index_col=0)
    custos = pd.read_csv(outputs_dir / "alocacao_custos.csv").set_index("cenario")
    return {
        "y": monthly_series(load_comexstat(), product_code=NCM_VEGETABLE_SEEDS),
        "previsao": pd.read_csv(
            outputs_dir / "previsao_total_12m.csv", index_col=0, parse_dates=True
        ),
        "metricas": metricas,
        "backtest": backtest,
        "mercados": pd.read_csv(outputs_dir / "previsao_mercados_12m.csv", parse_dates=["date"]),
        "cenarios": pd.read_csv(outputs_dir / "alocacao_cenarios.csv"),
        "custos": custos,
        "drift": pd.read_csv(outputs_dir / "monitoramento_drift.csv"),
        "manifesto": manifesto,
        "n_origens": int(backtest["origin"].nunique()),
        "horizonte": int(backtest["horizon"].max()),
        "campeao": str(metricas["MASE"].idxmin()),
        "economia": 1
        - custos["custo_total_usd"]["otimo_base"] / custos["custo_total_usd"]["proporcional"],
    }


def _kpi_cards(indicadores: dict[str, str]) -> str:
    cartoes = "".join(
        (
            f'<div class="card"><div class="valor">{valor}</div><div class="rotulo">{rotulo}</div></div>'
            for rotulo, valor in indicadores.items()
        )
    )
    return f'<div class="cards">{cartoes}</div>'


def build_dashboard(outputs_dir: Path = OUTPUTS_DIR, destino: Path | None = None) -> Path:
    register_template()
    dados = carregar_artefatos(outputs_dir)
    destino = destino or REPO_ROOT / "dashboard" / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    manifesto = dados["manifesto"]
    previsao, metricas, custos = (dados["previsao"], dados["metricas"], dados["custos"])
    modelo_intervalo = str(
        manifesto.get("metrics", {})
        .get("previsao", {})
        .get("modelo_do_intervalo", dados["campeao"])
    )
    custo = custos["custo_total_usd"]
    impacto_choque = (custo["otimo_seca"] - custo["otimo_base"]) / 1000000.0
    indicadores = {
        "Previsão de 12 meses (total)": f"US$ {previsao['yhat'].sum() / 1000000.0:,.1f} mi".replace(
            ".", ","
        ),
        "Melhor modelo no backtest": f"{dados['campeao']}, MASE {metricas['MASE'].min():.2f}".replace(
            ".", ","
        ),
        "Economia da alocação ótima": f"{dados['economia']:.1%} ante a regra proporcional".replace(
            ".", ","
        ),
        "Custo adicional sob choque de oferta": f"US$ {impacto_choque:,.2f} mi".replace(".", ","),
        "Drift da série-alvo": drift_kpi(dados["drift"]),
    }
    figuras = [
        fig_previsao(dados["y"], previsao, modelo_intervalo),
        fig_backtest(metricas, dados["n_origens"], dados["horizonte"]),
        fig_mercados(dados["mercados"]),
        fig_alocacao(dados["cenarios"], rotulo_choque(dados["cenarios"], manifesto)),
        fig_drift(dados["drift"]),
    ]
    fragmentos = [
        figura.to_html(full_html=False, include_plotlyjs="inline" if i == 0 else False)
        for i, figura in enumerate(figuras)
    ]
    periodo = next(
        (
            entrada.get("period")
            for entrada in manifesto.get("inputs", [])
            if entrada.get("name", "").startswith("comexstat")
        ),
        f"{dados['y'].index.min():%Y-%m} a {dados['y'].index.max():%Y-%m}",
    )
    executado_em = manifesto.get("run", {}).get("finished_at")
    gerado_em = datetime.now(UTC).strftime("%d/%m/%Y %H:%M UTC")
    procedencia = (
        f"Execução do pipeline concluída em {executado_em}."
        if executado_em
        else "Painel gerado sem manifesto de execução associado."
    )
    html = f"""<!DOCTYPE html>\n<html lang="pt-BR"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>SeedDemand: Painel de Demanda e Alocação</title>\n<style>\n body {{ font-family: {SERIF}; margin: 0; background: {FUNDO_PLOT}; color: {TINTA}; }}\n header {{ background: {MARROM_ESCURO}; color: {PAPEL}; padding: 22px 32px;\n          border-bottom: 3px solid {SEPIA}; }}\n header h1 {{ margin: 0; font-size: 22px; font-weight: 600; letter-spacing: .2px; }}\n header p {{ margin: 7px 0 0; opacity: .85; font-size: 13px; }}\n main {{ max-width: 1180px; margin: 0 auto; padding: 26px 16px 40px; }}\n .cards {{ display: grid; gap: 14px; margin-bottom: 24px;\n          grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); }}\n .card {{ background: {PAPEL}; border-radius: 4px; padding: 16px 18px;\n         border: 1px solid {MARROM_CLARO}; border-left: 4px solid {MARROM_ESCURO}; }}\n .card .valor {{ font-size: 18px; font-weight: 600; color: {MARROM_ESCURO}; }}\n .card .rotulo {{ font-size: 12px; color: {TINTA_SUAVE}; margin-top: 5px;\n                 font-variant: small-caps; letter-spacing: .4px; }}\n .painel {{ background: {PAPEL}; border-radius: 4px; padding: 12px;\n           margin-bottom: 20px; border: 1px solid {MARROM_CLARO}; }}\n footer {{ text-align: center; font-size: 12px; color: {TINTA_SUAVE};\n          padding: 0 16px 30px; line-height: 1.7; }}\n code {{ background: {FUNDO_PLOT}; padding: 1px 5px; border-radius: 3px; }}\n</style></head>\n<body>\n<header>\n  <h1>SeedDemand: previsão de demanda e alocação de sementes de hortaliças</h1>\n  <p>NCM 1209.91.00. Fontes: Comex Stat e NASA POWER.\n     Período dos dados: {periodo}. Página gerada em {gerado_em}.</p>\n</header>\n<main>\n{_kpi_cards(indicadores)}\n{"".join((f'<div class="painel">{fragmento}</div>' for fragmento in fragmentos))}\n</main>\n<footer>\n  {procedencia} Todos os indicadores desta página derivam dos artefatos em\n  <code>outputs/</code>, reproduzíveis por <code>seeddemand run</code>.\n</footer>\n</body></html>"""
    destino.write_text(html, encoding="utf-8")
    return destino
