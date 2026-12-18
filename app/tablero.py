import sys
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from componentes import AGUA, AZUL, GRIS, NARANJA, TEXTO, grafico, tabla  # noqa: E402
from src.metricas import brecha_tonelaje  # noqa: E402

PROC = RAIZ / "data" / "processed"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

st.set_page_config(page_title="Acarreo: lo registrado y lo medido", layout="wide")


def num(v, d=0):
    return "–" if pd.isna(v) else f"{round(v, d) + 0.0:,.{d}f}"


def etiqueta_dia(fecha):
    return f"{fecha.day} {MESES[fecha.month - 1]}"


@st.cache_data
def cargar(version: float):
    # version cambia cada vez que se vuelve a correr el pipeline, así no queda en caché un dato viejo
    ciclos = pd.read_parquet(PROC / "ciclos.parquet")
    ciclos["fecha"] = ciclos["llega_carguio"].dt.normalize()
    tel_dia = pd.read_parquet(PROC / "telemetria_dia.parquet")
    calidad = pd.read_parquet(PROC / "calidad_telemetria.parquet")
    perfil = pd.read_parquet(PROC / "perfil_detencion.parquet")
    verif = pd.read_parquet(PROC / "verificacion_consumo.parquet")
    return ciclos, tel_dia, calidad, perfil, verif


if not (PROC / "resumen.json").exists():
    st.title("Acarreo: lo registrado y lo medido")
    st.write("Faltan los datos procesados. Ejecuta primero `python -m src.extraer` y `python -m src.pipeline`.")
    st.stop()

ciclos, tel_dia, calidad, perfil, verif = cargar((PROC / "resumen.json").stat().st_mtime)

with st.sidebar:
    st.subheader("Filtros")
    fmin, fmax = ciclos["fecha"].min().date(), ciclos["fecha"].max().date()
    rango = st.date_input("Periodo", (fmin, fmax), min_value=fmin, max_value=fmax, format="DD/MM/YYYY")
    sel_camiones = st.multiselect("Camiones", sorted(ciclos["camion"].unique()), placeholder="Todos")
    sel_palas = st.multiselect("Equipos de carguío", sorted(ciclos["pala"].unique()), placeholder="Todos")

desde, hasta = (rango[0], rango[-1]) if isinstance(rango, (tuple, list)) and rango else (fmin, fmax)
filtro_equipos = pd.Series(True, index=ciclos.index)
if sel_camiones:
    filtro_equipos &= ciclos["camion"].isin(sel_camiones)
if sel_palas:
    filtro_equipos &= ciclos["pala"].isin(sel_palas)
c = ciclos[filtro_equipos & ciclos["fecha"].dt.date.between(desde, hasta)]

filtro_tel = tel_dia["fecha"].dt.date.between(desde, hasta)
if sel_camiones:
    filtro_tel &= tel_dia["camion"].isin(sel_camiones)
td = tel_dia[filtro_tel]

st.title("Acarreo: lo registrado y lo medido")
st.caption(f"Del {desde:%d/%m/%Y} al {hasta:%d/%m/%Y} · {c['camion'].nunique()} camiones · {num(len(c))} ciclos")

if c.empty:
    st.write("No hay ciclos con estos filtros.")
    st.stop()

flota = brecha_tonelaje(c)
b = flota.iloc[0] if len(flota) else pd.Series(float("nan"), index=flota.columns)
afect = c[c["cambio_turno"]]
FASES_CICLO = ["t_carguio", "t_ida", "t_descarga", "t_vuelta", "t_total"]
# Ciclos de referencia de todo el periodo: cada ciclo cuenta tantas veces como instantes de control contiene
base_ref = ciclos[filtro_equipos] if ciclos.loc[filtro_equipos, "instantes_control"].sum() else ciclos
referencia = base_ref.loc[base_ref.index.repeat(base_ref["instantes_control"]), FASES_CICLO].median()
t_medio_normal = base_ref.loc[~base_ref["cambio_turno"], "t_total"].mean()
horas_turno = afect["exceso_cambio_min"].sum() / 60
dias = c["fecha"].nunique()


def graficos_tonelaje(c, comparables, b):
    col1, col2 = st.columns(2)
    with col1:
        diario = comparables.groupby("fecha")[["toneladas", "toneladas_reales"]].sum()
        grafico({
            "chart": {"type": "line"},
            "series": [
                {"name": "Medidas", "data": diario["toneladas_reales"].round(0).tolist()},
                {"name": "Registradas", "data": diario["toneladas"].round(0).tolist()},
            ],
            "colors": [AZUL, GRIS],
            "stroke": {"width": 2, "curve": "straight"},
            "xaxis": {"categories": [etiqueta_dia(f) for f in diario.index], "tickAmount": 6,
                      "labels": {"rotate": 0}},
            "yaxis": {"min": 0},
        }, alto=300, titulo="Toneladas por día", formato_y="ton")
    with col2:
        bins = (comparables["toneladas_reales"] // 10 * 10).astype(int)
        hist = bins.value_counts().sort_index()
        hist = hist.reindex(range(int(hist.index.min()), int(hist.index.max()) + 10, 10), fill_value=0)
        ref = str(int(b["prom_registrada"] // 10 * 10))
        grafico({
            "chart": {"type": "bar"},
            "series": [{"name": "Viajes", "data": hist.tolist()}],
            "colors": [AZUL],
            "plotOptions": {"bar": {"columnWidth": "85%", "borderRadius": 3, "borderRadiusApplication": "end"}},
            "xaxis": {"categories": [str(i) for i in hist.index], "tickAmount": 14, "labels": {"rotate": 0},
                      "title": {"text": "Carga medida (t)"}},
            "annotations": {"xaxis": [{"x": ref, "borderColor": TEXTO, "strokeDashArray": 0,
                                       "label": {"text": f"Registro: {num(b['prom_registrada'], 0)} t",
                                                 "orientation": "horizontal", "borderColor": TEXTO,
                                                 "style": {"color": "#fff", "background": TEXTO}}}]},
        }, alto=300, titulo="Carga medida por viaje", formato_y="entero")

    por_pala = brecha_tonelaje(c, por="pala")
    extra = comparables.groupby("pala")["toneladas_reales"].agg(
        bajo_200=lambda s: 100 * (s < 200).mean(), sobre_250=lambda s: 100 * (s > 250).mean())
    por_pala = por_pala.merge(extra, left_on="pala", right_index=True).sort_values("prom_real")
    por_pala["dif_viaje"] = por_pala["prom_real"] - por_pala["prom_registrada"]

    col1, col2 = st.columns(2)
    with col1:
        grafico({
            "chart": {"type": "rangeBar"},
            "series": [{"name": "Carga", "data": [
                {"x": r.pala, "y": [round(r.prom_registrada, 1), round(r.prom_real, 1)]} for r in por_pala.itertuples()]}],
            "plotOptions": {"bar": {"horizontal": True, "isDumbbell": True, "dumbbellColors": [[GRIS, AZUL]]}},
            "legend": {"show": True, "showForSingleSeries": True, "position": "top", "horizontalAlign": "left",
                       "customLegendItems": ["Registrado", "Medido"], "markers": {"fillColors": [GRIS, AZUL]}},
            "xaxis": {"min": 180, "max": 250, "tickAmount": 7, "title": {"text": "Promedio por viaje (t)"}},
        }, alto=320, titulo="Promedio por equipo de carguío", formato_x="entero")
    with col2:
        muestra = comparables.sample(min(2500, len(comparables)), random_state=1)
        r = comparables["toneladas"].corr(comparables["toneladas_reales"])
        grafico({
            "chart": {"type": "scatter"},
            "series": [{"name": "Viaje", "data": muestra[["toneladas_reales", "toneladas"]].round(1).values.tolist()}],
            "colors": [AZUL],
            "markers": {"size": 4, "strokeWidth": 0, "fillOpacity": 0.35},
            "xaxis": {"type": "numeric", "min": 0, "max": 280, "tickAmount": 7, "title": {"text": "Medido (t)"}},
            "yaxis": {"title": {"text": "Registrado (t)"}},
            "legend": {"show": False},
        }, alto=296, titulo="Registrado frente a medido",
            nota=f"Cada punto es un viaje (muestra de {num(len(muestra))}). Correlación: {num(r, 2)}.",
            formato_y="entero", formato_x="entero")

    return por_pala


t_resumen, t_ton, t_turno, t_tel, t_ciclos = st.tabs(
    ["Resumen", "Tonelaje", "Cambio de turno", "Telemetría", "Ciclos"])

with t_resumen:
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Toneladas registradas", num(b["registradas"]), help="Solo ciclos con ambos valores.")
    k2.metric("Toneladas medidas por el sensor", num(b["reales"]), help="Solo ciclos con ambos valores.")
    k3.metric("Medido menos registrado", f"{num(b['brecha_t'])} t", help="Solo ciclos con ambos valores.")
    k4.metric("Horas-camión en cambio de turno", num(horas_turno, 1),
              help="Valor neto: tiempo de ciclo por encima de la referencia en los ciclos que cruzan las 06:45 o las 18:45.")

    if pd.notna(b["brecha_t"]):
        sentido = "más" if b["brecha_t"] >= 0 else "menos"
        st.markdown(f"""
**El tonelaje registrado no coincide con el medido.** En este periodo se registraron {num(b['registradas'])} t, pero el sensor
de carga midió {num(b['reales'])} t: {num(abs(b['brecha_t']))} t {sentido} ({num(abs(b['brecha_pct']), 1)} %).
El registro asigna casi el mismo valor a todos los viajes ({num(b['prom_registrada'], 1)} t de promedio), mientras
la carga medida varía entre equipos de carguío y viaje a viaje.
""")
    if not afect.empty:
        st.markdown(f"""
**El cambio de turno cuesta más de lo que parece.** Los ciclos que cruzan el cambio de turno duran
{num(afect['t_total'].median(), 0)} min de mediana, frente a {num(referencia['t_total'], 0)} min de los ciclos que
contienen un instante cualquiera a otras horas del día. Son {num(horas_turno, 1)} horas-camión en el periodo,
unas {num(horas_turno / dias, 1)} por día.
""")
    st.markdown("""
**La telemetría no cubre igual a toda la flota.** Hay camiones con ciclos completos sin una sola lectura de GPS
y dos equipos con un sensor distinto (sin cota, con otro contador de combustible). Cualquier indicador de
ralentí o consumo calculado con estos datos debe leerse con esa salvedad.
""")

with t_ton:
    comparables = c[c["toneladas"].notna() & c["toneladas_reales"].notna()]
    if comparables.empty:
        st.write("Ningún viaje de este filtro tiene a la vez tonelaje registrado y medido.")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Promedio registrado por viaje", f"{num(b['prom_registrada'], 1)} t")
    k2.metric("Promedio medido por viaje", f"{num(b['prom_real'], 1)} t")
    k3.metric("Variación del registro", f"± {num(comparables['toneladas'].std(), 1)} t", help="Desviación estándar entre viajes.")
    k4.metric("Variación medida", f"± {num(b['desv_real'], 1)} t", help="Desviación estándar entre viajes.")

    por_pala = graficos_tonelaje(c, comparables, b) if not comparables.empty else None

    if por_pala is not None:
        vista = por_pala[["pala", "ciclos", "prom_registrada", "prom_real", "dif_viaje", "brecha_pct",
                          "desv_real", "bajo_200", "sobre_250"]].rename(columns={
            "pala": "Equipo", "ciclos": "Viajes", "prom_registrada": "Registrado (t)", "prom_real": "Medido (t)",
            "dif_viaje": "Diferencia (t)", "brecha_pct": "Diferencia (%)", "desv_real": "Variación (t)",
            "bajo_200": "% bajo 200 t", "sobre_250": "% sobre 250 t"})
        tabla(vista, decimales={"Registrado (t)": 1, "Medido (t)": 1, "Diferencia (t)": 1, "Diferencia (%)": 1,
                                "Variación (t)": 1, "% bajo 200 t": 1, "% sobre 250 t": 1},
              orden=("Medido (t)", "desc"), buscar=False, titulo="Factor de carga por equipo",
              nota="El promedio medido es el factor que debería usarse para reportar la producción de cada equipo.")

    v = verif.rename(columns={
        "origen": "Origen", "destino": "Destino", "ciclos": "Viajes", "km_ida": "km cargado",
        "corr_real": "Consumo vs medido", "corr_registrada": "Consumo vs registrado"})
    v = v[["Origen", "Destino", "Viajes", "km cargado", "Consumo vs medido", "Consumo vs registrado"]]
    tabla(v, decimales={"km cargado": 1, "Consumo vs medido": 3, "Consumo vs registrado": 3},
          buscar=False, filas=12, titulo="Verificación con combustible",
          nota="Toda la flota y todo el periodo, sin filtros. Correlación entre los litros consumidos en el viaje "
               "cargado y cada tonelaje, por ruta. Un camión más pesado consume más: el consumo sigue al valor "
               "medido, no al registrado.")

    auditar = c[c["sin_medicion"] | c["carga_vacia"] | c["toneladas"].isna()].sort_values("llega_carguio")
    auditar = pd.DataFrame({
        "Inicio": auditar["llega_carguio"].dt.strftime("%Y-%m-%d %H:%M"), "Camión": auditar["camion"],
        "Equipo": auditar["pala"], "Origen": auditar["carguio"], "Destino": auditar["descarga"],
        "Registrado (t)": auditar["toneladas"], "Medido (t)": auditar["toneladas_reales"],
    })
    tabla(auditar, decimales={"Registrado (t)": 1, "Medido (t)": 1}, filas=8,
          titulo=f"Viajes a revisar ({num(len(auditar))})",
          nota="Viajes sin medición del sensor, con menos de 50 t medidas o sin tonelaje registrado.")

with t_turno:
    ton_equiv = horas_turno * 60 / t_medio_normal * b["prom_real"] if t_medio_normal > 0 else float("nan")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ciclos que cruzan el cambio", num(len(afect)))
    k2.metric("Duración típica de esos ciclos", f"{num(afect['t_total'].median(), 0)} min",
              help=f"Mediana. La de los ciclos de referencia es {num(referencia['t_total'], 0)} min.")
    k3.metric("Horas-camión perdidas", num(horas_turno, 1), help=f"Valor neto. {num(horas_turno / dias, 1)} por día.")
    k4.metric("Toneladas equivalentes", num(ton_equiv),
              help="Ciclos que cabrían en ese tiempo (con la duración media de un ciclo) por la carga media medida. "
                   "Es un máximo: supone que el carguío y la descarga podrían atender esos ciclos extra.")

    grafico({
        "chart": {"type": "area"},
        "series": [{"name": "Flota detenida", "data": perfil["pct_detenido"].round(1).tolist()}],
        "colors": [AZUL],
        "stroke": {"width": 2, "curve": "straight"},
        "fill": {"type": "solid", "opacity": 0.12},
        "xaxis": {"categories": perfil["hora"].tolist(), "tickAmount": 24, "labels": {"rotate": 0}},
        "yaxis": {"min": 0, "max": 100},
        "legend": {"show": False},
        "annotations": {"xaxis": [
            {"x": h, "borderColor": TEXTO, "strokeDashArray": 0,
             "label": {"text": "Cambio de turno", "orientation": "horizontal", "borderColor": TEXTO,
                       "style": {"color": "#fff", "background": TEXTO}}} for h in ("06:40", "18:40")]},
    }, alto=280, titulo="Porcentaje del tiempo con camiones detenidos, por hora del día",
        nota="Toda la flota y todo el periodo, a partir de la telemetría.", formato_y="pct")

    col1, col2 = st.columns(2)
    with col1:
        diario = afect.assign(cambio=afect["llega_carguio"].dt.hour.map(lambda h: "Mañana" if h < 12 else "Noche"))
        diario = (diario.groupby(["fecha", "cambio"])["exceso_cambio_min"].sum() / 60).unstack(fill_value=0)
        diario = diario.reindex(columns=["Mañana", "Noche"], fill_value=0)
        grafico({
            "chart": {"type": "bar", "stacked": True},
            "series": [{"name": col, "data": [[int(f.timestamp() * 1000), round(v, 2)] for f, v in diario[col].items()]}
                       for col in diario.columns],
            "colors": [AZUL, NARANJA],
            "plotOptions": {"bar": {"columnWidth": "70%", "borderRadius": 3, "borderRadiusApplication": "end",
                                    "borderRadiusWhenStacked": "last"}},
            "stroke": {"show": True, "width": 2, "colors": ["#ffffff"]},
            "xaxis": {"type": "datetime", "labels": {"format": "d MMM"}},
            "tooltip": {"x": {"format": "d MMM yyyy"}},
        }, alto=300, titulo="Horas-camión perdidas por día", formato_y="horas")
    with col2:
        series = [{"name": "Ciclo de referencia", "data": referencia[FASES_CICLO[:4]].round(1).tolist()}]
        if not afect.empty:
            fases = afect[FASES_CICLO[:4]].median()
            series.append({"name": "Ciclo que cruza el cambio de turno", "data": fases.round(1).tolist()})
        grafico({
            "chart": {"type": "bar"},
            "series": series,
            "colors": [GRIS, AZUL],
            "plotOptions": {"bar": {"horizontal": True, "barHeight": "70%", "borderRadius": 3,
                                    "borderRadiusApplication": "end"}},
            "stroke": {"show": True, "width": 2, "colors": ["#ffffff"]},
            "xaxis": {"categories": ["Carguío", "Viaje cargado", "Descarga", "Regreso vacío"]},
        }, alto=300, titulo="Dónde se va el tiempo (mediana por fase)", formato_x="min",
            nota="Referencia: ciclos de todo el periodo que contienen un instante cualquiera fuera del cambio de turno.")

    por_camion = afect.groupby("camion").agg(ciclos=("ciclo_id", "count"), duracion=("t_total", "mean"),
                                            referencia=("base_cambio_min", "first"),
                                            exceso=("exceso_cambio_min", "mean"),
                                            horas=("exceso_cambio_min", lambda s: s.sum() / 60))
    por_camion = por_camion.reset_index().rename(columns={
        "camion": "Camión", "ciclos": "Ciclos que cruzan el cambio", "duracion": "Duración media (min)",
        "referencia": "Referencia (min)", "exceso": "Exceso medio (min)", "horas": "Horas perdidas"})
    tabla(por_camion, decimales={"Duración media (min)": 1, "Referencia (min)": 1, "Exceso medio (min)": 1,
                                 "Horas perdidas": 1},
          buscar=False, titulo="Por camión",
          nota="La referencia es la duración media de los ciclos que contienen un instante cualquiera fuera del "
               "cambio de turno (cada 15 min, todo el periodo). Se compara así porque un instante fijo cae más "
               "seguido en ciclos largos.")

with t_tel:
    if sel_palas:
        st.caption("La telemetría se filtra por periodo y camión, no por equipo de carguío.")
    lit = td["litros"].sum()
    lit_r = td["litros_ralenti"].sum()
    k1, k2, k3 = st.columns(3)
    k1.metric("Horas con señal", num(td["h_con_dato"].sum()))
    k2.metric("Horas detenido con motor encendido", num(td["h_ralenti"].sum()))
    k3.metric("Litros en ralentí", num(lit_r), help=f"{num(100 * lit_r / lit if lit else 0, 1)} % del combustible estimado.")

    col1, col2 = st.columns(2)
    with col1:
        estados = td.groupby("camion")[["h_movimiento", "h_ralenti", "h_apagado"]].sum()
        grafico({
            "chart": {"type": "bar", "stacked": True},
            "series": [
                {"name": "En movimiento", "data": estados["h_movimiento"].round(0).tolist()},
                {"name": "Detenido, motor encendido", "data": estados["h_ralenti"].round(0).tolist()},
                {"name": "Detenido, motor apagado", "data": estados["h_apagado"].round(0).tolist()},
            ],
            "colors": [AZUL, NARANJA, AGUA],
            "plotOptions": {"bar": {"horizontal": True, "barHeight": "65%", "borderRadius": 3,
                                    "borderRadiusApplication": "end", "borderRadiusWhenStacked": "last"}},
            "stroke": {"show": True, "width": 2, "colors": ["#ffffff"]},
            "xaxis": {"categories": estados.index.tolist()},
        }, alto=300, titulo="Horas con señal por estado", formato_x="horas")
    with col2:
        cal = calidad if not sel_camiones else calidad[calidad["camion"].isin(sel_camiones)]
        grafico({
            "chart": {"type": "bar"},
            "series": [{"name": "Ciclos sin telemetría", "data": cal["pct_ciclos_sin_telemetria"].round(1).tolist()}],
            "colors": [AZUL],
            "plotOptions": {"bar": {"horizontal": True, "barHeight": "60%", "borderRadius": 3,
                                    "borderRadiusApplication": "end"}},
            "xaxis": {"categories": cal["camion"].tolist(), "max": 100},
            "legend": {"show": False},
        }, alto=300, titulo="Ciclos sin ninguna lectura de GPS", nota="Todo el periodo.", formato_x="pct")

    vista = cal[["camion", "lecturas", "seg_entre_lecturas", "horas_sin_senal", "pct_ciclos_sin_telemetria",
                 "pct_cota_nula", "caudal_negativo", "contador_vs_caudal"]].rename(columns={
        "camion": "Camión", "lecturas": "Lecturas", "seg_entre_lecturas": "Seg. entre lecturas",
        "horas_sin_senal": "Horas sin señal", "pct_ciclos_sin_telemetria": "% ciclos sin GPS",
        "pct_cota_nula": "% sin cota", "caudal_negativo": "Caudal negativo", "contador_vs_caudal": "Contador / caudal"})
    tabla(vista, decimales={"Seg. entre lecturas": 0, "Horas sin señal": 0, "% ciclos sin GPS": 1, "% sin cota": 1,
                            "Contador / caudal": 2}, buscar=False, titulo="Calidad de la señal por camión",
          nota="Todo el periodo. Contador / caudal compara el contador de combustible con el caudal integrado; "
               "1.00 indica que ambos sensores coinciden.")

with t_ciclos:
    vista = pd.DataFrame({
        "ID": c["ciclo_id"].astype(str), "Inicio": c["llega_carguio"].dt.strftime("%Y-%m-%d %H:%M"), "Camión": c["camion"],
        "Turno": c["turno"], "Equipo": c["pala"], "Origen": c["carguio"], "Destino": c["descarga"],
        "Registrado (t)": c["toneladas"], "Medido (t)": c["toneladas_reales"],
        "Carguío (min)": c["t_carguio"], "Ida (min)": c["t_ida"], "Descarga (min)": c["t_descarga"],
        "Regreso (min)": c["t_vuelta"], "Total (min)": c["t_total"],
        "Cambio de turno": c["cambio_turno"].map({True: "Sí", False: "No"}), "Lecturas GPS": c["lecturas"],
    }).sort_values("Inicio")
    tabla(vista, decimales={"Registrado (t)": 1, "Medido (t)": 1, "Carguío (min)": 1, "Ida (min)": 1,
                            "Descarga (min)": 1, "Regreso (min)": 1, "Total (min)": 1},
          filas=15, orden=("Inicio", "asc"), titulo="Ciclos del periodo filtrado")
