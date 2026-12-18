import numpy as np
import pandas as pd
import pytest

from src import metricas as m
from src.datos import limpiar_telemetria, normalizar_camion


def ts(texto):
    return pd.Timestamp(f"2026-08-20 {texto}")


def ciclo(cid, camion, inicio, minutos, reg=212.0, real=234.0):
    t0 = ts(inicio)
    marcas = np.cumsum([0] + list(minutos))
    cols = ["llega_carguio", "sale_cargado", "llega_descarga", "sale_vacio", "fin"]
    fila = {c: t0 + pd.Timedelta(minutes=float(v)) for c, v in zip(cols, marcas)}
    fila.update(ciclo_id=cid, camion=camion, toneladas=reg, toneladas_reales=real)
    return fila


def test_normalizar_camion():
    s = pd.Series(["CA-01", " ca-13 ", "CA24"])
    assert normalizar_camion(s).tolist() == ["CA01", "CA13", "CA24"]


def test_limpiar_telemetria_descarta_valores_imposibles():
    df = pd.DataFrame({
        "camion": ["CA-01"] * 3,
        "fecha_hora": [ts("10:00:00"), ts("10:00:05"), ts("10:00:10")],
        "x": [0.0, 1, 2], "y": [0.0, 0, 0],
        "cota": [760.0, -1926.0, 2385.0],
        "caudal": [40.0, -12.0, 30.0],
    })
    out = limpiar_telemetria(df)
    assert out["camion"].unique().tolist() == ["CA01"]
    assert out["caudal"].isna().tolist() == [False, True, False]
    assert out["cota"].isna().tolist() == [False, True, True]


def test_duraciones_por_fase():
    df = m.duraciones(pd.DataFrame([ciclo(1, "CA01", "10:00", [5, 6, 1, 8])]))
    fila = df.iloc[0]
    assert fila["t_carguio"] == pytest.approx(5)
    assert fila["t_ida"] == pytest.approx(6)
    assert fila["t_descarga"] == pytest.approx(1)
    assert fila["t_vuelta"] == pytest.approx(8)
    assert fila["t_total"] == pytest.approx(20)


def test_brecha_tonelaje_ignora_ciclos_sin_medicion():
    df = pd.DataFrame([
        ciclo(1, "CA01", "10:00", [5, 5, 1, 5], reg=200, real=220),
        ciclo(2, "CA01", "10:20", [5, 5, 1, 5], reg=200, real=240),
        ciclo(3, "CA01", "10:40", [5, 5, 1, 5], reg=200, real=np.nan),
    ])
    res = m.brecha_tonelaje(df).iloc[0]
    assert res["ciclos"] == 2
    assert res["brecha_t"] == pytest.approx(60)
    assert res["brecha_pct"] == pytest.approx(15)


def test_brecha_tonelaje_por_grupo():
    df = pd.DataFrame([
        ciclo(1, "CA01", "10:00", [5, 5, 1, 5], reg=200, real=180),
        ciclo(2, "CA03", "10:00", [5, 5, 1, 5], reg=200, real=250),
    ])
    res = m.brecha_tonelaje(df, por="camion").set_index("camion")
    assert res.loc["CA01", "brecha_t"] == pytest.approx(-20)
    assert res.loc["CA03", "brecha_t"] == pytest.approx(50)


def test_marcar_carga():
    df = m.marcar_carga(pd.DataFrame([
        ciclo(1, "CA01", "10:00", [5, 5, 1, 5], real=np.nan),
        ciclo(2, "CA01", "10:20", [5, 5, 1, 5], real=3.8),
        ciclo(3, "CA01", "10:40", [5, 5, 1, 5], real=240),
    ]))
    assert df["sin_medicion"].tolist() == [True, False, False]
    assert df["carga_vacia"].tolist() == [False, True, False]


def test_cambio_turno_marca_el_ciclo_que_cruza_la_pausa():
    filas = [ciclo(i, "CA01", f"0{h}:{mm:02d}", [5, 6, 1, 8]) for i, (h, mm) in enumerate([(4, 0), (4, 20), (5, 0)])]
    filas.append(ciclo(9, "CA01", "06:30", [5, 6, 1, 38]))
    df = m.marcar_cambio_turno(m.duraciones(pd.DataFrame(filas)))
    assert df["cambio_turno"].tolist() == [False, False, False, True]
    assert df["exceso_cambio_min"].tolist() == pytest.approx([0, 0, 0, 30])


def test_referencia_del_cambio_de_turno_pondera_ciclos_largos():
    # 04:00-04:10 contiene un instante de control (04:00); 04:10-04:40 contiene dos (04:15 y 04:30)
    filas = [ciclo(1, "CA01", "04:00", [2, 3, 1, 4]), ciclo(2, "CA01", "04:10", [5, 10, 5, 10]),
             ciclo(3, "CA01", "06:40", [5, 10, 5, 10])]
    df = m.marcar_cambio_turno(m.duraciones(pd.DataFrame(filas)))
    assert df["base_cambio_min"].iloc[0] == pytest.approx((10 + 30 + 30) / 3)
    assert df["instantes_control"].tolist() == [1, 2, 0]
    assert df["exceso_cambio_min"].tolist() == pytest.approx([0, 0, 30 - 70 / 3])


def test_instantes_de_control_excluyen_el_cambio_de_turno():
    instantes = m.instantes_control()
    assert 405 not in instantes and 1125 not in instantes
    assert 0 in instantes and 720 in instantes
    assert len(instantes) == 96 - 22


def telemetria(puntos):
    filas = []
    for seg, x, vel, caudal in puntos:
        filas.append({"camion": "CA01", "fecha_hora": ts("10:00:00") + pd.Timedelta(seconds=seg),
                      "x": x, "y": 0.0, "velocidad": vel, "caudal": caudal})
    return pd.DataFrame(filas)


def test_estados_de_telemetria():
    df = m.intervalos_telemetria(telemetria([
        (0, 0, 30, 120),
        (10, 80, 0, 25),
        (20, 80, 0, 25),
        (30, 80, 0, 0),
        (40, 80, 0, 0),
        (400, 80, 0, 0),
        (410, 80, 0, 0),
    ]))
    assert df["estado"].tolist() == ["movimiento", "ralenti", "ralenti", "apagado", "sin_dato", "apagado", "sin_dato"]
    assert df.loc[1, "litros"] == pytest.approx(25 * 10 / 3600)
    assert df.loc[4, "dt"] == 0


def test_velocidad_cero_con_desplazamiento_no_es_detencion():
    df = m.intervalos_telemetria(telemetria([(0, 0, 0, 120), (3, 8, 10, 120), (6, 16, 0, 120)]))
    assert df.loc[0, "estado"] == "movimiento"


def test_asignar_ciclo_por_fase():
    ciclos = pd.DataFrame([ciclo(1, "CA01", "10:00", [5, 6, 1, 8])])
    tel = m.intervalos_telemetria(telemetria([(60, 0, 0, 20), (420, 10, 20, 100), (680, 20, 0, 30),
                                              (900, 30, 20, 80), (1300, 40, 20, 80)]))
    a = m.asignar_ciclo(tel, ciclos)
    assert a["fase"].tolist() == ["carguio", "ida", "descarga", "vuelta"]
    assert (a["ciclo_id"] == 1).all()


def test_perfil_detencion_pondera_por_tiempo():
    df = m.intervalos_telemetria(telemetria([(0, 0, 0, 0), (100, 0, 30, 100), (110, 200, 30, 100), (120, 400, 0, 0)]))
    perfil = m.perfil_detencion(df).set_index("hora")
    assert perfil.loc["10:00", "pct_detenido"] == pytest.approx(100 * 100 / 120)


def test_resumen_telemetria_dia():
    df = m.intervalos_telemetria(telemetria([(0, 0, 30, 3600), (60, 1000, 0, 20), (120, 1000, 0, 0), (180, 1000, 0, 0)]))
    res = m.resumen_telemetria_dia(df).iloc[0]
    assert res["h_movimiento"] == pytest.approx(60 / 3600)
    assert res["h_ralenti"] == pytest.approx(60 / 3600)
    assert res["h_apagado"] == pytest.approx(60 / 3600)
    assert res["litros"] == pytest.approx(3600 * 60 / 3600 + 20 * 60 / 3600)
    assert res["litros_ralenti"] == pytest.approx(20 * 60 / 3600)


def ciclos_con_consumo(n, litros_por_t, columna_ruido="toneladas"):
    rng = np.random.default_rng(0)
    filas = []
    for i in range(n):
        real = 200 + 50 * rng.random()
        filas.append({"ciclo_id": i, "camion": f"CA0{i % 2 + 1}", "carguio": "TAJO", "descarga": "BOT",
                      "km_ida": 2.0 + rng.random(), "lecturas_ida": 10, "toneladas_reales": real,
                      "toneladas": 212 + rng.normal(0, 2), "t_ida": 6.0, "subida_ida_m": 50.0,
                      "llega_carguio": ts("10:00") + pd.Timedelta(days=i % 10)})
    df = pd.DataFrame(filas)
    df["litros_ida"] = 1.0 * df["km_ida"] + litros_por_t * df["toneladas_reales"] + rng.normal(0, 0.05, n)
    return df


def test_verificacion_y_regresion_de_consumo():
    df = ciclos_con_consumo(300, 0.02)
    verif = m.verificacion_consumo(df)
    assert len(verif) == 1 and verif.loc[0, "corr_real"] > 0.5
    assert verif.loc[0, "desnivel_m"] == pytest.approx(50)
    reg = m.regresion_consumo(df, "toneladas_reales")
    assert reg["litros_por_tonelada"] == pytest.approx(0.02, abs=0.002)
    assert reg["viajes"] == 300 and reg["dias"] == 10
    assert reg["t_agrupado_por_dia"] > 3
    assert abs(m.regresion_consumo(df, "toneladas")["t"]) < 3


def test_verificacion_ignora_rutas_con_pocos_viajes():
    assert m.viajes_para_consumo(ciclos_con_consumo(50, 0.02)).empty


def test_velocidad_cero_en_movimiento():
    df = m.intervalos_telemetria(telemetria([(0, 0, 0, 100), (10, 50, 18, 100), (20, 100, 0, 100), (30, 100, 0, 0)]))
    res = m.resumen_velocidad(df).iloc[0]
    assert res["pct_cero_en_movimiento"] == pytest.approx(100 / 3)


def test_paradas_largas_por_fase():
    ciclos = pd.DataFrame([ciclo(1, "CA01", "10:00", [5, 6, 1, 20])])
    puntos = [(400, 0, 20, 100)] + [(800 + 60 * i, 500, 0, 30) for i in range(8)] + [(1300, 900, 20, 100)]
    a = m.asignar_ciclo(m.intervalos_telemetria(telemetria(puntos)), ciclos)
    res = m.paradas(a)
    assert len(res) == 1
    fila = res.iloc[0]
    assert fila["fase"] == "vuelta"
    assert fila["duracion_s"] == pytest.approx(60 * 7)
    assert fila["min_hasta_fin_fase"] == pytest.approx((32 * 60 - 1220) / 60)
