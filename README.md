# SeedDemand

Motor de previsão de demanda e alocação de estoque para o comércio global de sementes de hortaliça.

Neste projeto eu peguei dados públicos de comércio (UN Comtrade e Comex Stat, sementes HS/NCM 1209) e de agroclima (NASA POWER) para montar um pipeline completo: análise exploratória, previsão de demanda mensal com SARIMA, Prophet e LSTM validados por backtest, alocação ótima de lotes por programação linear e uma camada de monitoramento de drift e viés. Tudo termina num dashboard que reúne os principais números.

## Fontes de dados

- UN Comtrade (HS 1209): comércio bilateral de sementes para semeadura, 10 países, 2015 a 2024.
- Comex Stat (NCM 1209): importação e exportação do Brasil por país, UF e mês.
- NASA POWER: agroclima diário em 5 polos produtores.

## Como executar

Requisito: Python 3.11 ou superior.

```text
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"

jupyter nbconvert --to notebook --execute --inplace notebooks\01_eda.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks\02_features.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks\03_forecast.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks\04_alocacao.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks\05_monitoramento.ipynb

python scripts\gerar_dashboard.py
```

Os notebooks rodam em sequência porque cada um lê o que o anterior gravou em `outputs/`. No fim, o dashboard atualizado fica em `dashboard\index.html` e abre direto no navegador, sem servidor.

Os resultados já gerados (previsões, backtest, alocação e dashboard) estão inclusos na pasta, então dá para conferir tudo sem rodar nada primeiro.

## Estrutura

- `src/seeddemand/`: o pacote (dados, features, modelos, avaliação, alocação, monitoramento, dashboard).
- `notebooks/`: os cinco passos do pipeline, já executados.
- `scripts/`: baixar dados e gerar o dashboard.
- `base_de_dados/`: os dados de entrada.
- `outputs/`: previsões, backtest e alocação gerados pelos notebooks.
- `dashboard/`: o painel final, um único HTML.

## Opcional

`python scripts\download_dados.py all` baixa os dados de novo direto das APIs. O endpoint público do Comtrade não exige chave, mas trunca em torno de 500 linhas por chamada, o que já está refletido nos dados incluídos aqui.