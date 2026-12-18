import json
import time

import pandas as pd

from src import metricas as m
from src.datos import PROCESADOS, RAW, cargar_ciclos, limpiar_telemetria, normalizar_camion


def _rango(serie: pd.Series, decimales=1) -> list:
    return [round(float(serie.min()), decimales), round(float(serie.max()), decimales)]


def cifras_tonelaje(ciclos: pd.DataFrame, verif: pd.DataFrame) -> dict:
    flota = m.brecha_tonelaje(ciclos).iloc[0]
    comp = ciclos[ciclos["toneladas"].notna() & ciclos["toneladas_reales"].notna()].copy()
    comp["fecha"] = comp["llega_carguio"].dt.normalize()
    comp["brecha"] = comp["toneladas_reales"] - comp["toneladas"]

    diario = comp.groupby("fecha")[["toneladas", "toneladas_reales"]].sum()
    comp["semana"] = comp["fecha"].dt.to_period("W-SUN")
    llenas = comp.groupby("semana")["fecha"].nunique().loc[lambda s: s == 7].index
    semanal = comp[comp["semana"].isin(llenas)].groupby(["semana", "camion"])["brecha"].mean()

    fr01 = comp[comp["pala"] == "FR01"]
    resto = comp[comp["pala"] != "FR01"]
    registrado_sin_carga = ciclos[ciclos["toneladas"].notna()
                                  & (ciclos["sin_medicion"] | ciclos["carga_vacia"])]
    positivas = verif.loc[verif["corr_real"] > 0, "corr_real"]
    ruta_subida = verif.loc[verif["desnivel_m"].idxmax()]

    return {
        "ciclos_comparables": int(flota["ciclos"]),
        "registradas": float(flota["registradas"]),
        "reales": float(flota["reales"]),
        "brecha_t": float(flota["brecha_t"]),
        "brecha_pct_sobre_registrado": float(flota["brecha_pct"]),
        "brecha_t_dia": float(flota["brecha_t"] / ciclos["llega_carguio"].dt.normalize().nunique()),
        "prom_registrada": float(flota["prom_registrada"]),
        "prom_real": float(flota["prom_real"]),
        "desv_registrada": float(comp["toneladas"].std()),
        "desv_real": float(flota["desv_real"]),
        "corr_registrada_real": float(comp["toneladas"].corr(comp["toneladas_reales"])),
        "dias_medido_mayor": int((diario["toneladas_reales"] > diario["toneladas"]).sum()),
        "dias": int(len(diario)),
        "pct_viajes_medido_mayor": float(100 * (comp["brecha"] > 0).mean()),
        "brecha_semanal_por_camion_t": _rango(semanal),
        "semanas_completas": [str(s) for s in llenas],
        "pct_viajes_sobre_250": float(100 * (comp["toneladas_reales"] > 250).mean()),
        "pct_viajes_bajo_200": float(100 * (comp["toneladas_reales"] < 200).mean()),
        "prom_real_por_equipo": comp.groupby("pala")["toneladas_reales"].mean().round(1).to_dict(),
        "fr01_sobreestimacion_t": float((fr01["toneladas"] - fr01["toneladas_reales"]).sum()),
        "fr01_pct_bajo_200": float(100 * (fr01["toneladas_reales"] < 200).mean()),
        "fr01_t_menos_que_resto": float(resto["toneladas_reales"].mean() - fr01["toneladas_reales"].mean()),
        "fr01_pct_menos_que_resto": float(100 * (1 - fr01["toneladas_reales"].mean() / resto["toneladas_reales"].mean())),
        "carguio_mediana_min": {"FR01": float(ciclos.loc[ciclos["pala"] == "FR01", "t_carguio"].median()),
                                "resto": float(ciclos.loc[ciclos["pala"] != "FR01", "t_carguio"].median())},
        "registrado_sin_carga_medida": int(len(registrado_sin_carga)),
        "registrado_sin_carga_medida_rango_t": _rango(registrado_sin_carga["toneladas"]),
        "medido_50t_o_mas_sin_registro": int((ciclos["toneladas"].isna() & (ciclos["toneladas_reales"] >= 50)).sum()),
        "medido_sin_registro": int((ciclos["toneladas"].isna() & ciclos["toneladas_reales"].notna()).sum()),
        "ciclos_sin_medicion": int(ciclos["sin_medicion"].sum()),
        "ciclos_vacios": int(ciclos["carga_vacia"].sum()),
        "verificacion_combustible": {
            "rutas": int(len(verif)),
            "consumo_sigue_real": int((verif["corr_real"] > 0).sum()),
            "consumo_sigue_registrada": int((verif["corr_registrada"] > 0).sum()),
            "corr_real_positivas": _rango(positivas, 2),
            "tiempo_sigue_real": int((verif["corr_tiempo_real"] > 0).sum()),
            "tiempo_sigue_registrada": int((verif["corr_tiempo_registrada"] > 0).sum()),
            "ruta_con_mas_subida": f"{ruta_subida['origen']} > {ruta_subida['destino']}",
            "ruta_con_mas_subida_desnivel_m": round(float(ruta_subida["desnivel_m"]), 1),
            "ruta_tiempo_corr_real": round(float(ruta_subida["corr_tiempo_real"]), 3),
            "ruta_tiempo_corr_registrada": round(float(ruta_subida["corr_tiempo_registrada"]), 3),
            "regresion_medido": m.regresion_consumo(ciclos, "toneladas_reales"),
            "regresion_registrado": m.regresion_consumo(ciclos, "toneladas"),
        },
        "turnos": comp.groupby("turno").agg(t_total_mediana=("t_total", "median"),
                                            real_prom=("toneladas_reales", "mean")).round(2).to_dict("index"),
        "operadores": int(ciclos["operador"].nunique()),
    }


def cifras_cambio_turno(ciclos: pd.DataFrame, perfil: pd.DataFrame, prom_real: float) -> dict:
    afect = ciclos[ciclos["cambio_turno"]]
    normales = ciclos[~ciclos["cambio_turno"]]
    control = ciclos.loc[ciclos.index.repeat(ciclos["instantes_control"])]
    t_medio = normales["t_total"].mean()
    dias = ciclos["llega_carguio"].dt.normalize().nunique()
    exceso_min = afect["exceso_cambio_min"].sum()

    def pct(bloques):
        p = perfil[perfil["bloque"].isin(bloques)]
        return float(100 * p["detenido"].sum() / p["dt"].sum())

    fuera = [b for b in perfil["bloque"]
             if not any(a <= b <= z for a, z in m.VENTANAS_CAMBIO_TURNO_MIN)]
    return {
        "ciclos_afectados": int(len(afect)),
        "mediana_afectados_min": float(afect["t_total"].median()),
        "mediana_control_min": float(control["t_total"].median()),
        "mediana_normal_min": float(normales["t_total"].median()),
        "media_normal_min": float(t_medio),
        "referencia_media_min": afect.groupby("camion")["base_cambio_min"].first().round(1).to_dict(),
        "vuelta_mediana_min": {"afectados": float(afect["t_vuelta"].median()),
                               "control": float(control["t_vuelta"].median()),
                               "normales": float(normales["t_vuelta"].median())},
        "exceso_horas": float(exceso_min / 60),
        "exceso_horas_dia": float(exceso_min / 60 / dias),
        "ciclos_equivalentes": float(exceso_min / t_medio),
        "toneladas_equivalentes": float(exceso_min / t_medio * prom_real),
        "pct_detenido_0640_0700": pct([400, 410]),
        "pct_detenido_1840_1900": pct([1120, 1130]),
        "pct_detenido_fuera_de_cambio": pct(fuera),
    }


def cifras_telemetria(calidad: pd.DataFrame, tel_dia: pd.DataFrame, intervalos: pd.DataFrame,
                      asignado: pd.DataFrame, ciclos: pd.DataFrame) -> dict:
    cal = calidad.set_index("camion")
    vel = m.resumen_velocidad(intervalos).set_index("camion")
    ralenti = intervalos["estado"] == "ralenti"
    ralenti_fase = asignado[asignado["estado"] == "ralenti"].groupby("fase")["litros"].sum()
    litros_r = float(intervalos.loc[ralenti, "litros"].sum())
    largas = m.paradas(asignado).merge(ciclos[["ciclo_id", "cambio_turno"]], on="ciclo_id")
    regreso = largas[(largas["fase"] == "vuelta") & ~largas["cambio_turno"]]
    return {
        "pct_ciclos_sin_telemetria": cal["pct_ciclos_sin_telemetria"].round(1).to_dict(),
        "seg_entre_lecturas_mediana": cal["seg_entre_lecturas"].round(1).to_dict(),
        "pct_cota_nula": cal["pct_cota_nula"].round(1).to_dict(),
        "contador_vs_caudal": cal["contador_vs_caudal"].round(3).to_dict(),
        "caudal_negativo": cal["caudal_negativo"].astype(int).to_dict(),
        "velocidad_p99_kmh": float(intervalos["velocidad"].quantile(0.99)),
        "pct_lecturas_sobre_60_kmh": float(100 * (intervalos["velocidad"] > 60).mean()),
        "pct_velocidad_cero_en_movimiento": vel["pct_cero_en_movimiento"].round(2).to_dict(),
        "litros_ralenti": litros_r,
        "litros_total": float(tel_dia["litros"].sum()),
        "pct_ralenti": float(100 * litros_r / tel_dia["litros"].sum()),
        "pct_ralenti_en_carguio_y_descarga": float(
            100 * ralenti_fase.reindex(["carguio", "descarga"]).fillna(0).sum() / litros_r),
        "paradas_5min_por_fase": largas.groupby("fase")["duracion_s"].agg(
            paradas="size", horas=lambda s: round(s.sum() / 3600, 1)).to_dict("index"),
        "paradas_5min_regreso_fuera_de_cambio": int(len(regreso)),
        "horas_paradas_5min_regreso_fuera_de_cambio": float(regreso["duracion_s"].sum() / 3600),
        "pct_paradas_regreso_que_terminan_junto_al_carguio": float(100 * (regreso["min_hasta_fin_fase"] <= 2).mean()),
    }


def main() -> None:
    inicio = time.time()
    PROCESADOS.mkdir(parents=True, exist_ok=True)

    ciclos = cargar_ciclos()
    ciclos = m.duraciones(ciclos)
    ciclos = m.marcar_carga(ciclos)
    ciclos = m.marcar_cambio_turno(ciclos)
    print(f"ciclos: {len(ciclos):,}")

    crudo = pd.read_parquet(RAW / "telemetria.parquet")
    crudo["camion"] = normalizar_camion(crudo["camion"])
    tel = limpiar_telemetria(crudo)
    intervalos = m.intervalos_telemetria(tel)
    print(f"lecturas de telemetría: {len(intervalos):,}")

    asignado = m.asignar_ciclo(intervalos, ciclos)
    por_ciclo = m.telemetria_por_ciclo(asignado)
    ciclos = ciclos.merge(por_ciclo, on="ciclo_id", how="left")
    ciclos["lecturas"] = ciclos["lecturas"].fillna(0).astype(int)

    calidad = m.calidad_telemetria(crudo, ciclos, por_ciclo)
    tel_dia = m.resumen_telemetria_dia(intervalos)
    perfil = m.perfil_detencion(intervalos)
    verif = m.verificacion_consumo(ciclos)

    ciclos.to_parquet(PROCESADOS / "ciclos.parquet", index=False)
    calidad.to_parquet(PROCESADOS / "calidad_telemetria.parquet", index=False)
    tel_dia.to_parquet(PROCESADOS / "telemetria_dia.parquet", index=False)
    perfil.to_parquet(PROCESADOS / "perfil_detencion.parquet", index=False)
    verif.to_parquet(PROCESADOS / "verificacion_consumo.parquet", index=False)

    tonelaje = cifras_tonelaje(ciclos, verif)
    datos = {
        "periodo": [str(ciclos["llega_carguio"].min()), str(ciclos["fin"].max())],
        "dias": int(ciclos["llega_carguio"].dt.normalize().nunique()),
        "camiones": int(ciclos["camion"].nunique()),
        "ciclos": int(len(ciclos)),
        "lecturas_telemetria": int(len(intervalos)),
        "tonelaje": tonelaje,
        "cambio_turno": cifras_cambio_turno(ciclos, perfil, tonelaje["prom_real"]),
        "telemetria": cifras_telemetria(calidad, tel_dia, intervalos, asignado, ciclos),
    }
    (PROCESADOS / "resumen.json").write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(datos, indent=2, ensure_ascii=False))
    print(f"listo en {time.time() - inicio:.0f} s")


if __name__ == "__main__":
    main()
