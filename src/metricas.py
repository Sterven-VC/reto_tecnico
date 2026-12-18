import numpy as np
import pandas as pd

FASES = {
    "t_carguio": ("llega_carguio", "sale_cargado"),
    "t_ida": ("sale_cargado", "llega_descarga"),
    "t_descarga": ("llega_descarga", "sale_vacio"),
    "t_vuelta": ("sale_vacio", "fin"),
    "t_total": ("llega_carguio", "fin"),
}

CARGA_VACIA_T = 50
INSTANTES_CAMBIO_TURNO = ((6, 45), (18, 45))
VENTANAS_CAMBIO_TURNO_MIN = ((330, 480), (1050, 1200))
PASO_CONTROL_MIN = 15
MAX_DT_S = 120
VEL_DETENIDO_KMH = 1.0
CAUDAL_MOTOR_ENCENDIDO = 5.0


def duraciones(ciclos: pd.DataFrame) -> pd.DataFrame:
    df = ciclos.copy()
    for col, (ini, fin) in FASES.items():
        df[col] = (df[fin] - df[ini]).dt.total_seconds() / 60
    return df


def marcar_carga(ciclos: pd.DataFrame) -> pd.DataFrame:
    df = ciclos.copy()
    df["sin_medicion"] = df["toneladas_reales"].isna()
    df["carga_vacia"] = df["toneladas_reales"] < CARGA_VACIA_T
    df["brecha_t"] = df["toneladas_reales"] - df["toneladas"]
    return df


def brecha_tonelaje(ciclos: pd.DataFrame, por=None) -> pd.DataFrame:
    df = ciclos[ciclos["toneladas"].notna() & ciclos["toneladas_reales"].notna()]
    claves = [por] if isinstance(por, str) else list(por or [])
    if not claves:
        df = df.assign(total="Flota")
        claves = ["total"]
    res = df.groupby(claves, observed=True).agg(
        ciclos=("ciclo_id", "count"),
        registradas=("toneladas", "sum"),
        reales=("toneladas_reales", "sum"),
        prom_registrada=("toneladas", "mean"),
        prom_real=("toneladas_reales", "mean"),
        desv_real=("toneladas_reales", "std"),
    )
    res["brecha_t"] = res["reales"] - res["registradas"]
    res["brecha_pct"] = 100 * res["brecha_t"] / res["registradas"]
    return res.reset_index()


def _ciclos_que_contienen(df: pd.DataFrame, minutos) -> list:
    dia = df["llega_carguio"].dt.normalize()
    indices = []
    for m in minutos:
        for desfase in (0, 1):
            t = dia + pd.Timedelta(days=desfase, minutes=m)
            indices.append(df.index[(df["llega_carguio"] <= t) & (df["fin"] > t)])
    return indices


def instantes_control() -> list:
    return [m for m in range(0, 1440, PASO_CONTROL_MIN)
            if not any(a <= m <= b for a, b in VENTANAS_CAMBIO_TURNO_MIN)]


def marcar_cambio_turno(ciclos: pd.DataFrame, instantes=INSTANTES_CAMBIO_TURNO) -> pd.DataFrame:
    # La referencia es la duración media de los ciclos que contienen instantes de control a otras
    # horas del día. Así ambos grupos tienen el mismo sesgo: un instante cae más seguido en ciclos largos.
    df = ciclos.copy()
    marca = pd.Series(False, index=df.index)
    for idx in _ciclos_que_contienen(df, [h * 60 + m for h, m in instantes]):
        marca.loc[idx] = True
    control = np.concatenate([i.to_numpy() for i in _ciclos_que_contienen(df, instantes_control())])
    base = df.loc[control].groupby("camion")["t_total"].mean()
    df["instantes_control"] = pd.Series(control).value_counts().reindex(df.index, fill_value=0).astype(int)
    df["cambio_turno"] = marca
    df["base_cambio_min"] = df["camion"].map(base)
    df["exceso_cambio_min"] = (df["t_total"] - df["base_cambio_min"]).where(marca, 0.0)
    return df


def intervalos_telemetria(tel: pd.DataFrame, max_dt=MAX_DT_S) -> pd.DataFrame:
    df = tel.sort_values(["camion", "fecha_hora"]).reset_index(drop=True)
    g = df.groupby("camion", sort=False)
    dt = (g["fecha_hora"].shift(-1) - df["fecha_hora"]).dt.total_seconds()
    dist = np.hypot(g["x"].shift(-1) - df["x"], g["y"].shift(-1) - df["y"])
    valido = (dt > 0) & (dt <= max_dt) & dist.notna()
    df["dt"] = dt.where(valido, 0.0)
    df["dist"] = dist.where(valido, 0.0)
    v_pos = (df["dist"] / df["dt"].replace(0, np.nan)) * 3.6
    detenido = (df["velocidad"] < VEL_DETENIDO_KMH) & (v_pos < VEL_DETENIDO_KMH)
    df["estado"] = np.select(
        [~valido, detenido & df["caudal"].isna(), detenido & (df["caudal"] > CAUDAL_MOTOR_ENCENDIDO), detenido],
        ["sin_dato", "sin_dato", "ralenti", "apagado"],
        "movimiento",
    )
    df["litros"] = df["caudal"].fillna(0) * df["dt"] / 3600
    return df


def asignar_ciclo(intervalos: pd.DataFrame, ciclos: pd.DataFrame) -> pd.DataFrame:
    cols = ["ciclo_id", "camion", "llega_carguio", "sale_cargado", "llega_descarga", "sale_vacio", "fin"]
    c = ciclos[cols].sort_values("llega_carguio")
    t = intervalos.sort_values("fecha_hora")
    m = pd.merge_asof(t, c, left_on="fecha_hora", right_on="llega_carguio", by="camion", direction="backward")
    m = m[m["fecha_hora"] < m["fin"]].copy()
    m["fase"] = np.select(
        [m["fecha_hora"] < m["sale_cargado"], m["fecha_hora"] < m["llega_descarga"], m["fecha_hora"] < m["sale_vacio"]],
        ["carguio", "ida", "descarga"],
        "vuelta",
    )
    return m


def telemetria_por_ciclo(asignado: pd.DataFrame) -> pd.DataFrame:
    a = asignado.assign(
        s_ralenti=asignado["dt"].where(asignado["estado"] == "ralenti", 0),
        km=asignado["dist"] / 1000,
    )
    total = a.groupby("ciclo_id").agg(lecturas=("fecha_hora", "size"), km=("km", "sum"),
                                      litros=("litros", "sum"), s_ralenti=("s_ralenti", "sum"))
    ida = a[a["fase"] == "ida"].groupby("ciclo_id").agg(lecturas_ida=("fecha_hora", "size"),
                                                        km_ida=("km", "sum"), litros_ida=("litros", "sum"),
                                                        cota_ini=("cota", "first"), cota_fin=("cota", "last"))
    ida["subida_ida_m"] = ida.pop("cota_fin") - ida.pop("cota_ini")
    res = total.join(ida, how="left")
    res["min_ralenti"] = res.pop("s_ralenti") / 60
    return res.reset_index()


def resumen_telemetria_dia(intervalos: pd.DataFrame) -> pd.DataFrame:
    df = intervalos.assign(fecha=intervalos["fecha_hora"].dt.normalize())
    horas = df.pivot_table(index=["camion", "fecha"], columns="estado", values="dt", aggfunc="sum", fill_value=0) / 3600
    horas = horas.reindex(columns=["movimiento", "ralenti", "apagado"], fill_value=0)
    horas.columns = [f"h_{c}" for c in horas.columns]
    litros = df.groupby(["camion", "fecha"]).agg(litros=("litros", "sum"))
    litros["litros_ralenti"] = df[df["estado"] == "ralenti"].groupby(["camion", "fecha"])["litros"].sum()
    res = horas.join(litros).fillna(0)
    res["h_con_dato"] = res[["h_movimiento", "h_ralenti", "h_apagado"]].sum(axis=1)
    return res.reset_index()


def paradas(asignado: pd.DataFrame, min_s=300) -> pd.DataFrame:
    # Tramos seguidos de lecturas detenidas dentro de una misma fase del ciclo
    a = asignado.sort_values(["camion", "fecha_hora"])
    det = a["estado"].isin(["ralenti", "apagado"])
    corte = (det != det.groupby(a["camion"]).shift()) | (a["fase"] != a.groupby("camion")["fase"].shift())
    grupo = corte.cumsum()
    fin_fase = np.select([a["fase"] == "carguio", a["fase"] == "ida", a["fase"] == "descarga"],
                         [a["sale_cargado"], a["llega_descarga"], a["sale_vacio"]], a["fin"])
    t = a.assign(grupo=grupo, fin_lectura=a["fecha_hora"] + pd.to_timedelta(a["dt"], unit="s"),
                 fin_fase=pd.to_datetime(fin_fase))[det]
    res = t.groupby("grupo").agg(camion=("camion", "first"), ciclo_id=("ciclo_id", "first"), fase=("fase", "first"),
                                 inicio=("fecha_hora", "first"), fin=("fin_lectura", "max"),
                                 fin_fase=("fin_fase", "first"), duracion_s=("dt", "sum"))
    res = res[res["duracion_s"] >= min_s]
    res["min_hasta_fin_fase"] = (res["fin_fase"] - res["fin"]).dt.total_seconds() / 60
    return res.reset_index(drop=True)


def perfil_detencion(intervalos: pd.DataFrame, paso_min=10) -> pd.DataFrame:
    df = intervalos[intervalos["estado"] != "sin_dato"]
    minuto = df["fecha_hora"].dt.hour * 60 + df["fecha_hora"].dt.minute
    bloque = (minuto // paso_min) * paso_min
    detenido = df["dt"].where(df["estado"].isin(["ralenti", "apagado"]), 0)
    res = pd.DataFrame({"bloque": bloque, "dt": df["dt"], "detenido": detenido}).groupby("bloque").sum()
    res["pct_detenido"] = 100 * res["detenido"] / res["dt"]
    res["hora"] = [f"{b // 60:02d}:{b % 60:02d}" for b in res.index]
    return res.reset_index()[["bloque", "hora", "pct_detenido", "dt", "detenido"]]


def resumen_velocidad(intervalos: pd.DataFrame, umbral_kmh=5.0) -> pd.DataFrame:
    df = intervalos[intervalos["dt"] > 0]
    v_pos = df["dist"] / df["dt"] * 3.6
    cero_en_movimiento = (df["velocidad"] < VEL_DETENIDO_KMH) & (v_pos >= umbral_kmh)
    res = pd.DataFrame({"camion": df["camion"], "cero_mov": cero_en_movimiento}).groupby("camion").agg(
        intervalos=("cero_mov", "size"), pct_cero_en_movimiento=("cero_mov", "mean"))
    res["pct_cero_en_movimiento"] *= 100
    return res.reset_index()


def calidad_telemetria(tel_crudo: pd.DataFrame, ciclos: pd.DataFrame, por_ciclo: pd.DataFrame) -> pd.DataFrame:
    df = tel_crudo.sort_values(["camion", "fecha_hora"])
    g = df.groupby("camion", sort=False)
    dt = (g["fecha_hora"].shift(-1) - df["fecha_hora"]).dt.total_seconds()
    dcomb = g["combustible"].shift(-1) - df["combustible"]
    ok = (dt > 0) & (dt <= MAX_DT_S) & dcomb.between(0, 50)
    litros_caudal = (df["caudal"].clip(lower=0) * dt / 3600).where(ok)
    base = pd.DataFrame({
        "camion": df["camion"], "dt": dt, "hueco_h": dt.where(dt > 300, 0) / 3600,
        "cota_nula": df["cota"].isna(), "rumbo_nulo": df["rumbo"].isna(), "caudal_neg": df["caudal"] < 0,
        "litros_caudal": litros_caudal, "litros_contador": dcomb.where(ok),
    })
    res = base.groupby("camion").agg(
        lecturas=("dt", "size"), seg_entre_lecturas=("dt", "median"), horas_sin_senal=("hueco_h", "sum"),
        pct_cota_nula=("cota_nula", "mean"), pct_rumbo_nulo=("rumbo_nulo", "mean"),
        caudal_negativo=("caudal_neg", "sum"), litros_caudal=("litros_caudal", "sum"),
        litros_contador=("litros_contador", "sum"),
    )
    res[["pct_cota_nula", "pct_rumbo_nulo"]] *= 100
    res["contador_vs_caudal"] = res.pop("litros_contador") / res.pop("litros_caudal")
    cob = ciclos[["ciclo_id", "camion"]].merge(por_ciclo[["ciclo_id", "lecturas"]], on="ciclo_id", how="left")
    cob["sin_tel"] = cob["lecturas"].isna()
    res["ciclos"] = cob.groupby("camion").size()
    res["pct_ciclos_sin_telemetria"] = 100 * cob.groupby("camion")["sin_tel"].mean()
    return res.reset_index()


def viajes_para_consumo(ciclos: pd.DataFrame, min_ciclos=100) -> pd.DataFrame:
    df = ciclos[(ciclos["km_ida"] > 0.3) & (ciclos["lecturas_ida"] >= 5) & (ciclos["toneladas_reales"] >= 100)
                & ciclos["toneladas"].notna()]
    viajes_ruta = df.groupby(["carguio", "descarga"])["ciclo_id"].transform("size")
    return df[viajes_ruta >= min_ciclos]


def verificacion_consumo(ciclos: pd.DataFrame, min_ciclos=100) -> pd.DataFrame:
    df = viajes_para_consumo(ciclos, min_ciclos)
    filas = []
    for (origen, destino), g in df.groupby(["carguio", "descarga"]):
        filas.append({
            "origen": origen, "destino": destino, "ciclos": len(g), "km_ida": g["km_ida"].mean(),
            "desnivel_m": g["subida_ida_m"].median(),
            "corr_real": g["litros_ida"].corr(g["toneladas_reales"]),
            "corr_registrada": g["litros_ida"].corr(g["toneladas"]),
            "corr_tiempo_real": g["t_ida"].corr(g["toneladas_reales"]),
            "corr_tiempo_registrada": g["t_ida"].corr(g["toneladas"]),
        })
    return pd.DataFrame(filas).sort_values("ciclos", ascending=False).reset_index(drop=True)


def regresion_consumo(ciclos: pd.DataFrame, columna="toneladas_reales", min_ciclos=100) -> dict:
    # Litros del viaje cargado contra el tonelaje, con efectos fijos de ruta y camión y controlando los km.
    # El segundo t agrupa los errores por día, por si los viajes de un mismo día no son independientes.
    df = viajes_para_consumo(ciclos, min_ciclos)
    ruta = df["carguio"] + " > " + df["descarga"]
    fijos = pd.get_dummies(pd.DataFrame({"ruta": ruta, "camion": df["camion"]}), drop_first=True, dtype=float)
    x = np.column_stack([np.ones(len(df)), df[columna], df["km_ida"], fijos.to_numpy()])
    y = df["litros_ida"].to_numpy()
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    residuo = y - x @ coef
    n, k = x.shape
    inversa = np.linalg.pinv(x.T @ x)
    error = np.sqrt(residuo @ residuo / (n - k) * inversa[1, 1])
    dia = df["llega_carguio"].dt.normalize().to_numpy()
    grupos = pd.unique(dia)
    centro = np.zeros((k, k))
    for g in grupos:
        v = x[dia == g].T @ residuo[dia == g]
        centro += np.outer(v, v)
    ajuste = len(grupos) / (len(grupos) - 1) * (n - 1) / (n - k)
    error_dia = np.sqrt(ajuste * (inversa @ centro @ inversa)[1, 1])
    return {"litros_por_tonelada": float(coef[1]), "t": float(coef[1] / error),
            "t_agrupado_por_dia": float(coef[1] / error_dia), "viajes": int(n), "dias": int(len(grupos))}
