-- Calidad de la telemetría por camión. PostgreSQL, solo lectura.
-- telemetria tiene unos 2.3 millones de filas: estas consultas tardan algunos segundos.
SET statement_timeout = '300s';

-- Lecturas, periodo y sensores vacíos
SELECT camion,
       count(*) AS lecturas,
       min(fecha_hora) AS desde, max(fecha_hora) AS hasta,
       round(100 * avg((cota IS NULL)::int), 1)  AS pct_sin_cota,
       round(100 * avg((rumbo IS NULL)::int), 1) AS pct_sin_rumbo,
       count(*) FILTER (WHERE caudal < 0)        AS caudal_negativo
FROM telemetria
GROUP BY camion
ORDER BY camion;

-- Ciclos sin ninguna lectura de GPS entre el inicio y el fin
SELECT c.camion,
       count(*) AS ciclos,
       count(*) FILTER (WHERE NOT EXISTS (
           SELECT 1 FROM telemetria t
           WHERE t.camion = substr(c.camion, 1, 2) || '-' || substr(c.camion, 3)
             AND t.fecha_hora >= c.llega_carguio AND t.fecha_hora < c.fin
       )) AS ciclos_sin_gps
FROM ciclos c
GROUP BY c.camion
ORDER BY c.camion;
