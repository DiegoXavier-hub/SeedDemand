WITH anual AS (
    SELECT
        t.ano,
        pr.codigo,
        pr.rotulo,
        f.fluxo,
        SUM(f.valor_usd) AS valor_usd,
        SUM(f.peso_kg)   AS peso_kg,
        SUM(f.valor_usd) / NULLIF(SUM(f.peso_kg), 0) AS preco_unitario
    FROM fato_comercio_mensal f
    JOIN dim_tempo   t  ON t.sk_tempo    = f.sk_tempo
    JOIN dim_produto pr ON pr.sk_produto = f.sk_produto
    GROUP BY t.ano, pr.codigo, pr.rotulo, f.fluxo
)
SELECT
    ano,
    codigo,
    rotulo,
    fluxo,
    valor_usd,
    peso_kg,
    preco_unitario,
    preco_unitario / NULLIF(
        LAG(preco_unitario) OVER (PARTITION BY codigo, fluxo ORDER BY ano), 0
    ) - 1 AS variacao_yoy
FROM anual
ORDER BY codigo, fluxo, ano
