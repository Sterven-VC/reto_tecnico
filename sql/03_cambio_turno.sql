-- Duración del ciclo y cambio de turno. PostgreSQL, solo lectura.
SET statement_timeout = '120s';

-- Mediana de cada fase según la hora en que empieza el ciclo
SELECT extract(hour FROM llega_carguio)::int AS hora,
       count(*) AS ciclos,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM sale_cargado - llega_carguio) / 60)::numeric, 1) AS carguio_min,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM llega_descarga - sale_cargado) / 60)::numeric, 1) AS ida_min,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM sale_vacio - llega_descarga) / 60)::numeric, 1) AS descarga_min,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM fin - sale_vacio) / 60)::numeric, 1) AS vuelta_min,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM fin - llega_carguio) / 60)::numeric, 1) AS total_min
FROM ciclos
GROUP BY 1
ORDER BY 1;

-- Horas-camión por encima de lo normal en los ciclos que cruzan las 06:45 o las 18:45.
-- La referencia es la duración media de los ciclos que contienen instantes de control cada 15 min,
-- fuera de 05:30-08:00 y 17:30-20:00. Un instante cualquiera cae más seguido en ciclos largos, así
-- que los dos grupos se eligen de la misma forma.
WITH c AS (
    SELECT ciclo_id, camion, llega_carguio, fin,
           extract(epoch FROM fin - llega_carguio) / 60 AS total_min
    FROM ciclos
),
instantes AS (
    SELECT m, m IN (405, 1125) AS cambio
    FROM generate_series(0, 1425, 15) AS m
    WHERE m IN (405, 1125) OR NOT (m BETWEEN 330 AND 480 OR m BETWEEN 1050 AND 1200)
),
pares AS (
    SELECT c.*, i.cambio
    FROM c
    CROSS JOIN instantes i
    CROSS JOIN (VALUES (0), (1)) AS d(dias)
    WHERE date_trunc('day', c.llega_carguio) + make_interval(days => d.dias, mins => i.m) >= c.llega_carguio
      AND date_trunc('day', c.llega_carguio) + make_interval(days => d.dias, mins => i.m) < c.fin
),
referencia AS (
    SELECT camion, avg(total_min) AS media_min
    FROM pares WHERE NOT cambio GROUP BY camion
),
afectados AS (
    SELECT DISTINCT ciclo_id, camion, total_min FROM pares WHERE cambio
)
SELECT count(*)                                                                     AS ciclos_que_cruzan,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY a.total_min)::numeric, 1) AS mediana_min,
       round((sum(a.total_min - r.media_min) / 60)::numeric, 1)                     AS horas_camion_perdidas
FROM afectados a JOIN referencia r USING (camion);
