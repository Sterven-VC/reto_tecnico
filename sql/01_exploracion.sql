-- Exploración inicial. PostgreSQL, solo lectura.
SET statement_timeout = '120s';

-- Tablas y columnas
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;

-- Periodo y volumen de ciclos
SELECT count(*) AS ciclos, count(DISTINCT camion) AS camiones,
       min(llega_carguio) AS desde, max(fin) AS hasta
FROM ciclos;

-- El identificador del camión no se escribe igual en las dos tablas
SELECT 'ciclos' AS tabla, camion FROM ciclos GROUP BY camion
UNION ALL
SELECT 'telemetria', camion FROM telemetria GROUP BY camion
ORDER BY 1, 2;

-- ¿Cada ciclo termina cuando empieza el siguiente del mismo camión? Casi siempre; hay algunos con hueco
SELECT count(*) FILTER (WHERE siguiente = fin) AS encadenados,
       count(*) FILTER (WHERE siguiente > fin) AS con_hueco,
       count(*) FILTER (WHERE siguiente < fin) AS solapados
FROM (
    SELECT fin, lead(llega_carguio) OVER (PARTITION BY camion ORDER BY llega_carguio) AS siguiente
    FROM ciclos
) s
WHERE siguiente IS NOT NULL;
