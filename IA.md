# Uso de IA en este reto

Usé Claude como asistente durante todo el reto. Yo me conecté al servidor, exploré la base en DBeaver, abrí
el túnel SSH, definí cómo trabajar y qué entregar, revisé cada resultado y decidí qué se quedaba. La IA
escribió la mayor parte del código, ejecutó la descarga con el túnel abierto, hizo la exploración sobre los
datos descargados y redactó los primeros borradores.

## Cómo organicé el trabajo
El reto fue por etapas y no pasaba a la siguiente sin revisar la anterior:

1. Entender los datos antes de plantear nada. Revisé en DBeaver qué tablas y columnas había y cuántos ciclos,
   y con eso corregí el plan inicial, que estaba escrito para una base genérica.
2. Partir de hipótesis concretas del acarreo. La IA propuso la lista (cambio de turno, carga útil, colas,
   ralentí, registrado frente a medido, sensores), yo la ajusté a lo que la base permitía probar y, antes de
   cerrar, pedí volver a contrastarla con la premisa del reto. Las que no tenían
   datos para probarse quedaron descartadas y explicadas en el README.
3. No dar nada por hecho. Cuando la IA supuso que `caudal` medía el ralentí, le pedí que lo demostrara con
   los datos, y las cifras centrales del hallazgo (totales, promedios, correlación y valores por equipo) tenían
   que salir igual en Python y en SQL sobre el servidor.
4. Elegir el hallazgo con criterio. Entre los candidatos me quedé con el tonelaje como principal porque es el
   más grande, se repite todos los días y se puede comprobar por dos caminos; los demás quedaron como
   secundarios.
5. Construir para quien tiene que actuar. Elegí Streamlit frente a una aplicación en React porque el
   entregable es el análisis y no una plataforma, y definí cómo debía verse el tablero: gráficos con
   ApexCharts, tablas con DataTables y modo claro.
6. Revisar con otros ojos. Pedí auditorías independientes de las cifras, el código y la seguridad del
   repositorio, corregí lo que encontraron y reescribí partes del README para que se entienda sin contexto.

## Qué me dio

- Un plan por fases con hipótesis típicas de acarreo (cambio de turno, carga útil, colas, ralentí, registrado
  frente a medido, sensores).
- La estructura del repositorio y la conexión por túnel SSH en modo solo lectura.
- Los scripts de extracción, el pipeline, las pruebas, el tablero y las consultas SQL.
- La exploración de las hipótesis sobre los Parquet y las cifras del README.

## Qué estaba mal o corregí

Al armar el plan y explorar los datos:

- Las consultas del plan usaban nombres genéricos (`camion_id`, `lat`, `lon`) porque la IA no había visto la
  base. Las adapté a las columnas reales (`camion`, coordenadas `x`, `y`) al explorar el catálogo en DBeaver.
- Dio por hecho que `caudal` era consumo de combustible y servía para medir ralentí, solo por el nombre de la
  columna. Le pedí que lo demostrara: el caudal integrado en el tiempo coincide con el contador de combustible.
- Supuso que `combustible` era el nivel del tanque. Es un contador acumulado: sus valores van de unos 184000 a
  más de 2 millones según el camión, muy por encima de lo que cabe en un tanque, y avanza al mismo ritmo que el
  caudal integrado.
- Ubicó el cambio de turno a las 06:30. El perfil de detención por hora mostró que el pico está entre 06:40 y
  07:00, así que se movió a las 06:45.
- Propuso usar el tiempo de viaje para probar qué tonelaje es real. Salió mixto (7 de 12 rutas) y quedó solo
  como apoyo en la ruta con más subida.
- Escribió que 66 viajes tenían tonelaje registrado sin medición del sensor. Al recontar, 17 de esos 66
  tampoco tenían registro: son 49, y además aparecieron 33 viajes medidos sin registro.
- Escribió que en FR01 un tercio de los viajes quedaba bajo 200 t sin recalcularlo; en realidad es el 40 %.
- Las tablas del tablero se desbordaban en columnas estrechas, con las cabeceras desalineadas y la paginación
  sin páginas. Lo vi al revisar el tablero en el navegador.
- En la exploración, con scripts que no quedaron en el repositorio, algunas consultas DuckDB usaban una
  sintaxis de lambda antigua y `round` sobre listas, y fallaban al ejecutarlas.

En la primera auditoría independiente:

- La pérdida del cambio de turno se medía contra la mediana de los ciclos normales. Eso tenía un sesgo: un
  instante fijo cae más seguido en ciclos largos, así que a cualquier hora del día aparecía un exceso. Con una
  referencia elegida de la misma forma, a otras horas, bajó de 150.8 a 110 horas-camión.
- Afirmó que el 70 % de la flota estaba detenida entre 06:40 y 07:00, frente al 37 %. Ese 70 % era un solo
  bloque de 10 min; para todo el tramo es 64 %, frente a 38 %.
- Daba una brecha semanal de entre 5 y 28 t por camión, pero los extremos salían de una semana de solo 2 días.
  Con semanas completas es de 15 a 26 t.
- El nombre real de la base había quedado escrito en mis notas de trabajo. Se reemplazó por un marcador
  antes de subir nada.
- El tablero se caía con un filtro sin viajes comparables y mostraba nan con otros. Ahora hay pruebas para
  esos casos.
- `components.html` está obsoleto en Streamlit 1.68. Se cambió por `st.iframe` y se fijaron las versiones en
  `requirements.txt`.
- El comentario de la consulta de viajes a revisar en `sql/02` no coincidía con el filtro: devolvía 66 en vez
  de 49.

En la segunda auditoría, después de corregir lo anterior:

- Las horas perdidas en el cambio de turno se pasaban a ciclos dividiendo por la mediana del ciclo. Para saber
  cuántos ciclos caben en un tiempo hay que usar la duración media: bajó de unos 330 a 280 ciclos (66000 t).
- El texto del tablero tenía el signo fijo: al filtrar por FR01 decía que el sensor medía más aunque la cifra
  salía negativa. Ahora cambia según el signo.
- La regresión con combustible solo daba errores clásicos. Agrupando los errores por día, el t baja de 3.1 a
  2.1; el README da los dos.

En la tercera auditoría:

- El sensor de combustible de CA04 deja de funcionar el 27 de agosto: el caudal queda en 0 con el camión en
  marcha y el contador no avanza. Se revisó que la prueba con combustible se sostiene sin esos viajes (0.017 L
  por tonelada, t = 3.1) y el README lo explica, junto con su efecto en el ralentí.
- El total de toneladas del primer párrafo es el de los 8664 viajes con ambos valores, no el del mes completo.
  Se aclaró en el README y en el tablero.
- Los comandos de la sección de instalación estaban fuera de bloques de código y en GitHub se veían juntos en
  una sola línea. Se corrigió.

Al final pedí una revisión aparte, con otro modelo y sobre los mismos datos, y comprobé lo que encontró:

- El README decía que no se sabía de dónde salía el tonelaje registrado. Esa revisión encontró que es 234.954
  menos un décimo del medido: exacto en 1207 viajes y a 1 t o menos en el 77 %. Lo recalculé y cambié el
  hallazgo y las limitaciones.
- Nadie había visto que la noche del 4 al 5 de septiembre no tiene ningún ciclo aunque tres camiones
  recorrieron entre 134 y 181 km. Lo verifiqué con la telemetría y quedó en Otros hallazgos.

## Cómo verifiqué lo que dio

- Todas las cifras del README las genera el pipeline en `data/processed/resumen.json`. Las principales
  (tonelaje, cambio de turno, cobertura de GPS) también se comprobaron con las consultas de `sql/` ejecutadas
  directamente en el servidor, y coinciden.
- Pedí tres auditorías independientes: otros agentes, sin acceso a la base, recalcularon cada cifra del
  README desde los datos crudos y revisaron el código, la seguridad del repositorio y la redacción. Lo que
  encontraron está en la lista de arriba.
- Las funciones de cálculo tienen pruebas con casos armados a mano (`tests/test_metricas.py`) y el tablero se
  prueba con filtros extremos (`tests/test_tablero.py`).
- El tablero se revisó pestaña por pestaña en el navegador.
- Las conclusiones que dependen de un supuesto (qué mide cada sensor, en qué hora están los datos) están
  escritas como supuestos en el README, con la prueba que los respalda o como pregunta abierta.
