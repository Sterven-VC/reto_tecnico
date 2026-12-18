-- Tonelaje registrado frente a tonelaje medido. PostgreSQL, solo lectura.
SET statement_timeout = '120s';

-- Flota: cuánto se registró, cuánto se midió y cuánto se parecen
SELECT count(*)                                              AS ciclos,
       round(sum(toneladas)::numeric, 0)                     AS registradas,
       round(sum(toneladas_reales)::numeric, 0)              AS medidas,
       round(sum(toneladas_reales - toneladas)::numeric, 0)  AS diferencia,
       round((100 * sum(toneladas_reales - toneladas) / sum(toneladas))::numeric, 1) AS diferencia_pct,
       round(stddev(toneladas)::numeric, 1)                  AS desv_registrada,
       round(stddev(toneladas_reales)::numeric, 1)           AS desv_medida,
       round(corr(toneladas, toneladas_reales)::numeric, 2)  AS correlacion
FROM ciclos
WHERE toneladas IS NOT NULL AND toneladas_reales IS NOT NULL;

-- Por equipo de carguío: el factor medido cambia según el equipo, el registrado no
SELECT pala,
       count(*)                                         AS viajes,
       round(avg(toneladas)::numeric, 1)                AS registrado,
       round(avg(toneladas_reales)::numeric, 1)         AS medido,
       round(avg(toneladas_reales - toneladas)::numeric, 1) AS diferencia,
       round(stddev(toneladas_reales)::numeric, 1)      AS desv_medida,
       round(100 * avg((toneladas_reales < 200)::int), 1) AS pct_bajo_200,
       round(100 * avg((toneladas_reales > 250)::int), 1) AS pct_sobre_250
FROM ciclos
WHERE toneladas IS NOT NULL AND toneladas_reales IS NOT NULL
GROUP BY pala
ORDER BY medido DESC;

-- El registro no sigue a la carga: promedio registrado por tramo de carga medida
SELECT (floor(toneladas_reales / 20) * 20)::int AS tramo_medido,
       count(*)                                 AS viajes,
       round(avg(toneladas)::numeric, 1)        AS registrado_promedio
FROM ciclos
WHERE toneladas IS NOT NULL AND toneladas_reales IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- Viajes sin medición o casi vacíos que igual figuran con tonelaje registrado (49)
SELECT ciclo_id, camion, pala, carguio, descarga, llega_carguio,
       round(toneladas::numeric, 1) AS registrado, round(toneladas_reales::numeric, 1) AS medido
FROM ciclos
WHERE toneladas IS NOT NULL
  AND (toneladas_reales IS NULL OR toneladas_reales < 50)
ORDER BY llega_carguio;

-- Viajes con carga medida de 50 t o más que no tienen tonelaje registrado (33)
SELECT ciclo_id, camion, pala, carguio, descarga, llega_carguio,
       round(toneladas_reales::numeric, 1) AS medido
FROM ciclos
WHERE toneladas IS NULL AND toneladas_reales >= 50
ORDER BY llega_carguio;
