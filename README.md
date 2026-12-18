STEVEN JEANPIEERS VERA CARRANZA
# La mina mueve un 10.7 % más de lo que registra

En un mes de operación, del 15 de agosto al 14 de septiembre de 2026, 6 camiones, 8747 ciclos; los 8664 viajes
que tienen los dos valores suman 1835101 t en el registro de producción. El sensor de carga de esos mismos
viajes suma 2030905 t. Hay 195804 t que se
movieron y no aparecen en el registro: un 10.7% más de lo registrado, unas 6300 t por día.

El registro le asigna a casi todos los viajes el mismo valor (211.8 t, con una variación de apenas ± 2.3 t),
mientras que la carga medida cambia según el equipo que carga y según el viaje. Por eso la operación no ve
cuánto mueve de verdad ni qué equipo de carguío llena bien los camiones y cuál no.

## Qué encontré

- Por viaje, el registro marca 211.8 t en promedio y casi no cambia de un viaje a otro (± 2.3 t). El sensor
  marca 234.4 t y varía mucho más (± 17.9 t).
- La diferencia no es un mal día ni un camión: el medido supera al registrado los 31 días, en el 95.4 % de los
  viajes y en los 6 camiones en cada una de las 4 semanas completas (entre 15 y 26 t por viaje según la semana
  y el camión).
- El registro no sigue a la carga: se calcula al revés. En casi todos los viajes el registrado es 234.954 menos
  un décimo de lo medido (exacto en 1207 viajes, a 1 t o menos en el 77 % y a 3 t o menos en el 96.8 %). Por
  eso, cuando el camión va más cargado, el registro baja (correlación de -0.67). El registro no es una medición
  del viaje.
- El factor real depende del equipo de carguío. CF02 y PH02 cargan en promedio 238 a 239 t por viaje; el
  cargador FR01 carga 198.9 t. Con un factor único, la producción de FR01 se sobrestima en 8469 t en el mes y
  la de los demás equipos se subestima.
- La dispersión es grande: el 7.5 % de los viajes supera las 250 t y el 2.6 % no llega a 200 t. En FR01, el
  40 % de los viajes queda por debajo de 200 t.
- 49 viajes figuran con tonelaje registrado (209 a 235 t) aunque el sensor no midió nada o midió menos de 50 t.
  Al revés, 33 viajes con 50 t o más medidas no tienen tonelaje registrado, y 17 no tienen ninguno de los dos.

## Por qué importa

- La producción reportada, el cumplimiento del plan y el costo por tonelada se calculan sobre una cifra que
  está un 9.6 % por debajo de lo medido. Cualquier conciliación con planta o con el modelo de bloques arrastra ese
  error.
- Con un valor fijo por viaje no hay forma de detectar sobrecarga ni subcarga. La operación no sabe que FR01
  deja los camiones con un 16 % menos de carga que el resto, ni que hay viajes por encima de 250 t.
- Los viajes casi vacíos que igual suman tonelaje inflan la producción de esos turnos y esconden problemas de
  carguío o de registro.

## Qué propongo

1. Reportar la producción con el tonelaje del sensor de carga y revisar la fórmula con la que el sistema
   calcula el registrado. Mientras se hace el cambio, usar como mínimo un factor por equipo de carguío (la tabla "Factor de carga por equipo" del tablero).
2. Revisar el carguío de FR01: carga unas 38 t menos por viaje que el promedio de los demás equipos y además
   tarda casi el doble en cargar (9.8 min de mediana frente a unos 5.5 min del resto).
3. Controlar a diario los viajes sin medición, casi vacíos o sin registro (la tabla "Viajes a revisar" del
   tablero) y los que superan 250 t, contra la capacidad nominal del camión.
4. Averiguar por qué no se registró ningún ciclo la noche del 4 al 5 de septiembre y avisar cuando un turno
   quede sin ciclos mientras los camiones se mueven.

## Cómo lo verifiqué

1. Dos caminos independientes, el mismo resultado. Los números salen del pipeline en Python sobre los datos
   descargados (todos quedan en `data/processed/resumen.json`) y también de consultas SQL ejecutadas
   directamente en el servidor (`sql/02_tonelaje.sql`). Ambos dan 1835101 t, 2030905 t y una correlación
   de -0.67.
2. Prueba física con el combustible. Un camión más cargado consume más. Comparé por ruta los litros
   consumidos en el viaje cargado con cada tonelaje. En 10 de 12 rutas el consumo sube con el tonelaje medido;
   con el registrado, solo en 1 de 12. Las correlaciones son débiles (entre 0.04 y 0.25 donde son positivas),
   lo esperable porque el consumo también depende del tráfico y del operador, pero el signo es consistente.
   Para no depender de correlaciones ruta por ruta, ajusté además una regresión con todos esos viajes, con
   efectos fijos de ruta y de camión y controlando los km recorridos: cada tonelada medida suma 0.018 L al
   viaje cargado (t = 3.1, 6066 viajes; t = 2.1 si los errores se agrupan por día, por si los viajes de un
   mismo día no son independientes). Con el tonelaje registrado el efecto no se distingue de cero (t = -0.4),
   aunque esa prueba tiene poca potencia porque el registrado casi no varía. En la ruta con más subida (TAJO
   JUSTA a STK-738-SUL7, unos 300 m de desnivel) el tiempo del viaje cargado también crece con la carga medida
   (0.28) y no con la registrada (-0.02). En 821 de esos viajes, 816 de CA04, el caudal marca 0 porque su
   sensor dejó de funcionar; sin ellos el resultado se mantiene: 0.017 L por tonelada, t = 3.1 y 2.1 agrupando
   por día.
3. Antes de usar el combustible confirmé qué mide. Integrando CAUDAL en el tiempo se obtiene lo mismo que el
   contador COMBUSTIBLE (relación 0.99 a 1.00 en CA01, CA03, CA04 y CA24). Así, CAUDAL es un flujo por
   hora en la misma unidad que el contador, y COMBUSTIBLE es un contador acumulado, no el nivel del tanque.
   Tomo la unidad como litros por la magnitud de los valores; la base no lo documenta.
4. Cruce entre tablas. El ID del camión se escribe CA-01 en TELEMETRIA y CA01 en CICLOS; sin normalizarlo, 
   el cruce da vacío. Cada lectura GPS se asigna a su ciclo y a la fase del ciclo por hora.
5. Pruebas automáticas (`tests/`): 18 pruebas de las métricas con casos construidos a mano y 8 del tablero con
   filtros extremos.

## Qué descarté

- Diferencias entre turnos (A frente a B): mismo tiempo de ciclo (20.3 y 20.1 min) y misma carga medida (234.0 y
  234.9 t).
- Exceso de velocidad: el percentil 99 está en 50 km/h y las lecturas sobre 60 km/h son el 0.002 %. Sin los
  límites por tramo no hay un hallazgo defendible.
- Tramos lentos: sin el trazado de las vías ni su velocidad de diseño, una zona lenta no se distingue de una
  curva o una rampa.
- Comparar operadores: son 159 para 6 camiones y cada uno trabaja en rutas y equipos distintos. La comparación
  directa mezcla al operador con la ruta, así que no la usé.
- Alarmas y destino incorrecto del material: no hay tabla de eventos ni leyes del material.
- Usar VELOCIDAD = 0 como camión detenido: el sensor marca 0 mientras el camión avanza a más de 5 km/h en el
  0.3 % al 2.1 % de los intervalos según el camión. Para las detenciones uso también la velocidad calculada con
  la posición.
- Contar registros de telemetría: un camión envía una lectura cada 2 s y otro cada 11 s. Todo se pondera por
  tiempo.
- Tomar COMBUSTIBLE como nivel de tanque: es un contador acumulado (punto 3 de la verificación).

## Otros hallazgos

- Una noche sin registro. Entre las 17:30 del 4 de septiembre y las 06:56 del 5 no hay ningún ciclo en toda la
  flota: 13.4 horas, un turno de noche completo, cuando una noche normal registra unos 155 ciclos. Pero el GPS
  muestra que CA01, CA13 y CA24 siguieron trabajando: recorrieron entre 134 y 181 km cada uno. Con los km que
  hace cada camión por ciclo serían hasta unos 100 ciclos, unas 24000 t que no figuran en ningún registro. No
  puedo confirmar que cada vuelta llevara carga, así que es un máximo.
- Cambio de turno. Los 289 ciclos que cruzan las 06:45 o las 18:45 duran 49 min de mediana, frente a 23 min
  de los ciclos que contienen un instante cualquiera a otras horas del día, y el tiempo se va en el regreso
  vacío (31 min frente a 6). Entre las 06:40 y las 07:00 los camiones pasan detenidos el 64 % del tiempo (66 %
  entre las 18:40 y las 19:00), frente al 38 % fuera de los horarios de cambio de turno. Son unas 110 horas-camión en el mes
  (3.5 por día). Si el carguío y la descarga pudieran atender esos viajes, equivaldrían como máximo a unos 280
  ciclos o 66000 t.
- Telemetría desigual. CA03 no tiene ninguna lectura GPS en el 42 % de sus ciclos. CA13 y CA23 usan otro equipo de telemetría:
  no registran cota y su contador de combustible no coincide con el caudal (relación de 4.23 y 2.03). CA13
  además reporta caudal negativo en 2841 lecturas. CA04 deja de reportar combustible desde el 27 de agosto:
  el caudal queda en 0 aunque el camión esté en marcha y el contador no avanza. Cualquier indicador de ralentí o consumo por camión sale
  sesgado.
- Ralentí. Con la señal disponible, 6453 L (el 7.1 % del combustible estimado) se consumen con el camión
  detenido y el motor encendido, sobre todo en carguío y descarga (el 73 % de esos litros). Es un mínimo:
  desde el 27 de agosto las paradas de CA04 cuentan como motor apagado porque su sensor no marca consumo.

## Qué construí

- `src/extraer.py`: descarga las dos tablas a Parquet con una conexión de solo lectura y verifica que las filas
  coincidan con el servidor.
- `src/pipeline.py` y `src/metricas.py`: calculan duraciones por fase, tonelaje registrado frente a medido,
  cambio de turno, estados de la telemetría y la verificación con combustible. Todas las cifras de este README
  quedan en `data/processed/resumen.json`.
- `app/tablero.py`: tablero en Streamlit (gráficos con ApexCharts y tablas con DataTables) con filtros por
  periodo, camión y equipo de carguío. Incluye el factor de carga por equipo y la lista de viajes a revisar.
- `sql/`: las consultas para comprobar los números directamente en la base, por ejemplo desde DBeaver.
- `tests/`: pruebas de las métricas y del tablero.

El tablero tiene cinco vistas:

- Resumen: las cifras principales del mes y un párrafo corto sobre el tonelaje, el cambio de turno y la telemetría.
- Tonelaje: compara lo registrado con lo medido por día, por viaje y por equipo de carguío, con el factor de
  carga por equipo y la lista de viajes a revisar.
- Cambio de turno: muestra a qué hora del día se detienen los camiones, cuántas horas se pierden cada día y en
  qué parte del ciclo se va ese tiempo.
- Telemetría: indica cuánto tiempo pasa cada camión en movimiento, detenido con el motor encendido o detenido
  con el motor apagado, y cuáles tienen ciclos sin GPS.
- Ciclos: lista cada ciclo del periodo filtrado con sus tiempos por fase y su tonelaje registrado y medido.

## Cómo reproducir

Se necesita Python 3.12 y acceso SSH al servidor del reto. El usuario, la contraseña, la IP y el nombre de la
base llegan en el correo de GUNJOP, por eso no están en este repositorio.

Instalar las dependencias:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copiar el .env y completar el nombre de la base, el usuario y la contraseña:

```powershell
Copy-Item .env.example .env
```

Se abre un túnel SSH para conectarse al servidor y obtener los datos de la base de datos. Esa terminal se deja
abierta hasta que termine la extracción con Python:

```
ssh -N -L 5433:localhost:5432 <usuario>@<ip_del_servidor>
```

Con el túnel abierto la base queda disponible en `localhost:5433`, que es la dirección que lee `.env`.

Descargar los datos, calcular las métricas y abrir el tablero:

```
python -m src.extraer
python -m src.pipeline
streamlit run app/tablero.py
```

Las pruebas se ejecutan con `python -m pytest`. Los datos quedan en `data/`, que no se sube al repositorio.

## Estructura

```
app/          tablero en Streamlit
src/          extracción, limpieza, métricas y pipeline
sql/          consultas de verificación (PostgreSQL)
tests/        pruebas
README.md     hallazgo, verificación y cómo reproducir
IA.md         qué hizo la IA y qué se corrigió
```

## Limitaciones y preguntas para la operación

- Sé cómo se relacionan las dos columnas (234.954 menos un décimo del medido), pero no por qué. Puede ser un
  error de configuración del sistema que registra, que parte de un valor nominal y resta una parte de la
  lectura del sensor, o la forma en que se prepararon los datos del reto. Con solo estas dos columnas tampoco
  se puede saber cuál se deriva de cuál; lo que inclina a favor del sensor es la verificación con combustible.
  Es lo primero que preguntaría a la operación.
- No conozco la capacidad nominal de los camiones ni la calibración del sensor de carga. La verificación con
  combustible respalda al sensor, pero no reemplaza una calibración en báscula.
- Las horas de los datos se tomaron como hora local; el cambio de turno a las 06:45 y 18:45 es consistente con
  eso.
- Fuera del cambio de turno hay 559 paradas de 5 min o más en el regreso vacío (104 horas en el mes). Solo el
  8 % termina junto al carguío, así que no son cola para cargar. No las ubiqué en un mapa de la mina, y sin eso
  no sé si son cruces, pausas o esperas. Además, cada ciclo empieza justo donde termina el anterior (en 8655 de
  8741 casos), así que cualquier espera entre dos ciclos queda dentro del regreso vacío; por eso ahí aparecen
  tanto el cambio de turno como estas paradas. Es lo siguiente que revisaría.
