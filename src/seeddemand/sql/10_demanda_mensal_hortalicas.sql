SELECT
    t.data,
    p.nome_pais                       AS pais_destino,
    SUM(f.valor_usd)                  AS valor_usd,
    SUM(f.peso_kg)                    AS peso_kg,
    AVG(SUM(f.valor_usd)) OVER (
        PARTITION BY p.nome_pais
        ORDER BY t.data
        ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
    )                                 AS valor_usd_mm12
FROM fato_comercio_mensal f
JOIN dim_tempo   t  ON t.sk_tempo   = f.sk_tempo
JOIN dim_pais    p  ON p.sk_pais    = f.sk_pais
JOIN dim_produto pr ON pr.sk_produto = f.sk_produto
WHERE pr.codigo = 12099100
  AND f.fluxo = 'export'
GROUP BY t.data, p.nome_pais
ORDER BY p.nome_pais, t.data
