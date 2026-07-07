SELECT
    f.ano,
    rep.nome_pais AS exportador,
    par.nome_pais AS importador,
    f.valor_usd,
    f.peso_kg,
    RANK() OVER (PARTITION BY f.ano ORDER BY f.valor_usd DESC) AS posicao
FROM fato_comercio_anual f
JOIN dim_pais rep ON rep.sk_pais = f.sk_reporter
JOIN dim_pais par ON par.sk_pais = f.sk_parceiro
WHERE f.fluxo = 'export'
  AND par.nome_pais <> 'Mundo'
QUALIFY posicao <= 10
ORDER BY f.ano, posicao
