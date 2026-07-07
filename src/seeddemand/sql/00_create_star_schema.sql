CREATE OR REPLACE TABLE dim_tempo AS
SELECT
    CAST(strftime(d, '%Y%m') AS INTEGER) AS sk_tempo,
    CAST(d AS DATE)                      AS data,
    EXTRACT(year    FROM d)              AS ano,
    EXTRACT(month   FROM d)              AS mes,
    EXTRACT(quarter FROM d)              AS trimestre
FROM (
    SELECT unnest(generate_series(DATE '2015-01-01', DATE '2024-12-01',
                                  INTERVAL '1 month')) AS d
);

CREATE OR REPLACE TABLE dim_pais AS
SELECT row_number() OVER (ORDER BY nome_pais) AS sk_pais, nome_pais
FROM (
    SELECT DISTINCT partner  AS nome_pais FROM v_comercio_mensal
    UNION
    SELECT DISTINCT partner  FROM v_comercio_anual
    UNION
    SELECT DISTINCT reporter FROM v_comercio_anual
);

CREATE OR REPLACE TABLE dim_produto AS
SELECT row_number() OVER (ORDER BY codigo) AS sk_produto, codigo, rotulo, fonte
FROM (
    SELECT DISTINCT product_code AS codigo,
                    product_label AS rotulo,
                    'NCM8' AS fonte
    FROM v_comercio_mensal
    UNION
    SELECT DISTINCT product_code, product_label, 'HS4' FROM v_comercio_anual
);

CREATE OR REPLACE TABLE fato_comercio_mensal AS
SELECT
    t.sk_tempo,
    p.sk_pais,
    pr.sk_produto,
    m.flow             AS fluxo,
    m.state            AS uf,
    m.value_usd        AS valor_usd,
    m.weight_kg        AS peso_kg,
    m.unit_price_usd_kg AS preco_unitario
FROM v_comercio_mensal m
JOIN dim_tempo   t  ON t.ano = m.year AND t.mes = m.month
JOIN dim_pais    p  ON p.nome_pais = m.partner
JOIN dim_produto pr ON pr.codigo = m.product_code AND pr.fonte = 'NCM8';

CREATE OR REPLACE TABLE fato_comercio_anual AS
SELECT
    a.year              AS ano,
    rep.sk_pais         AS sk_reporter,
    par.sk_pais         AS sk_parceiro,
    a.flow              AS fluxo,
    a.value_usd         AS valor_usd,
    a.weight_kg         AS peso_kg,
    a.unit_price_usd_kg AS preco_unitario
FROM v_comercio_anual a
JOIN dim_pais rep ON rep.nome_pais = a.reporter
JOIN dim_pais par ON par.nome_pais = a.partner;

CREATE OR REPLACE TABLE fato_clima_mensal AS
SELECT
    v.location                                    AS local,
    CAST(strftime(date_trunc('month', v.date), '%Y%m') AS INTEGER) AS sk_tempo,
    any_value(v.hemisphere)                       AS hemisferio,
    avg(v.T2M)                                    AS t2m_media,
    min(v.T2M_MIN)                                AS t2m_minima,
    max(v.T2M_MAX)                                AS t2m_maxima,
    sum(v.PRECTOTCORR)                            AS precipitacao_mm,
    avg(v.ALLSKY_SFC_SW_DWN)                      AS radiacao_mj_m2_dia,
    avg(v.RH2M)                                   AS umidade_relativa_pct
FROM v_clima_diario v
GROUP BY 1, 2;
