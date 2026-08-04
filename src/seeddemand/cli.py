from __future__ import annotations
import argparse
import sys
from pathlib import Path
from seeddemand import __version__
from seeddemand.config import DATA_DIR, OUTPUTS_DIR

EXIT_OK = 0
EXIT_FAILURE = 1


def _titulo(texto: str) -> None:
    print(f"\n{texto}\n{'=' * len(texto)}")


def _cmd_run(args: argparse.Namespace) -> int:
    from seeddemand.pipeline import run_pipeline

    _titulo("Execucao do pipeline SeedDemand")
    print(f"  dados  : {args.data_dir}")
    print(f"  saidas : {args.outputs_dir}")
    resultado = run_pipeline(data_dir=args.data_dir, outputs_dir=args.outputs_dir)
    previsao = resultado.forecast
    alocacao = resultado.allocation
    monitoramento = resultado.monitoring
    print("\nPrevisao")
    print(f"  melhor modelo       : {previsao.champion}")
    print(f"  origens do backtest : {previsao.n_origins}")
    for modelo, valor in previsao.metrics["MASE"].items():
        print(f"    MASE {modelo:<15} {valor:.3f}")
    print("\nAlocacao")
    print(f"  status do LP        : {alocacao.base.status}")
    print(f"  custo proporcional  : US$ {alocacao.proportional_cost_usd:,.0f}")
    print(f"  custo otimo         : US$ {alocacao.base.total_cost_usd:,.0f}")
    print(f"  economia            : {alocacao.saving_ratio:.1%}")
    print("\nMonitoramento")
    alvo = monitoramento.drift.loc[monitoramento.drift["coluna"] == "exportacao_usd"]
    if not alvo.empty:
        linha = alvo.iloc[0]
        print(f"  drift da serie-alvo : {linha['status']} (PSI {linha['psi']:.2f})")
    print(f"  economia anual      : US$ {monitoramento.value.annual_saving_usd:,.0f}")
    if resultado.manifest.warnings:
        print("\nAvisos registrados no manifesto:")
        for aviso in resultado.manifest.warnings:
            print(f"  - {aviso}")
    print(f"\n{len(resultado.written)} artefato(s) escrito(s) em {resultado.outputs_dir}")
    if not args.sem_painel:
        from seeddemand.reporting import build_dashboard

        print(f"Painel: {build_dashboard(outputs_dir=args.outputs_dir)}")
    return EXIT_OK


def _cmd_dashboard(args: argparse.Namespace) -> int:
    from seeddemand.reporting import MissingArtefactsError, build_dashboard

    _titulo("Geracao do painel")
    try:
        destino = build_dashboard(outputs_dir=args.outputs_dir)
    except MissingArtefactsError as exc:
        print(f"  [FALHA] {exc}")
        return EXIT_FAILURE
    print(f"  painel gerado: {destino}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="seeddemand",
        description="Previsao de demanda e alocacao de lotes de sementes de hortalicas a partir de dados publicos de comercio exterior.",
    )
    parser.add_argument("--version", action="version", version=f"seeddemand {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    executar = sub.add_parser("run", help="executa previsao, alocacao e monitoramento")
    executar.add_argument("--data-dir", type=Path, default=DATA_DIR)
    executar.add_argument("--outputs-dir", type=Path, default=OUTPUTS_DIR)
    executar.add_argument("--sem-painel", action="store_true", help="nao gerar o painel")
    executar.set_defaults(func=_cmd_run)
    painel = sub.add_parser("dashboard", help="regenera o painel a partir dos artefatos")
    painel.add_argument("--outputs-dir", type=Path, default=OUTPUTS_DIR)
    painel.set_defaults(func=_cmd_dashboard)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"\n[ERRO] {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_FAILURE


if __name__ == "__main__":
    raise SystemExit(main())
