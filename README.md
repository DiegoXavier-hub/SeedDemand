# SeedDemand

Previsão de demanda e otimização de alocação de estoque de sementes de hortaliças no comércio
global, a partir de dados públicos de comércio exterior e agroclimatologia.

```bash
pip install -e .
seeddemand run
```

Um comando vai do dado bruto ao painel: previsão, backtest, alocação, monitoramento e relatório.
A execução leva cerca de um minuto.



## O que esse pipeline faz

1. Carrega Comex Stat (comércio mensal brasileiro, NCM 1209) e NASA POWER (agroclima diário),
   validando ambos contra contratos de schema declarados.
2. Seleciona a ordem SARIMA por AIC na janela inicial e compara quatro modelos (naïve sazonal,
   SARIMA, Prophet e LSTM) sob backtest de origem móvel, com teste de Diebold-Mariano.
3. Projeta doze meses no agregado e nos seis maiores mercados de destino.
4. Converte a previsão em quilogramas e resolve a alocação de lotes por programação linear,
   comparando com a regra proporcional e simulando um choque de oferta.
5. Monitora drift (PSI e KS), viés por segmento e gatilho de retreino, e traduz o ganho de
   acurácia em redução de estoque de segurança.

## Resultados da execução de referência

| Modelo | MASE | MAE (US$/mês) |
|---|---|---|
| Prophet | 1,133 | 543.867 |
| SARIMA | 1,223 | 586.311 |
| Naïve sazonal | 1,247 | 598.034 |
| LSTM | 1,408 | 674.654 |

- Diebold-Mariano do Prophet contra o naïve: p = 0,120. A vantagem é real, porém não significativa
  a 5%, e está reportada assim.
- Alocação ótima: US$ 859.872 contra US$ 1.384.420 da regra proporcional, redução de 37,9%.
- Choque de seca de 40% em Uberlândia: custo sobe para US$ 2.402.914.
- Drift da série-alvo: PSI 1,15 com KS p = 0,002, classificado como alerta.
- Ganho de acurácia equivalente a US$ 111.675 de estoque de segurança, ou US$ 27.919 por ano.

## Fontes

- Comex Stat (MDIC): <https://comexstat.mdic.gov.br>
- NASA POWER: <https://power.larc.nasa.gov/docs/services/api/>

Autor: Diego Henrique Xavier. Licença MIT.
