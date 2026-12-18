import datetime as dt
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parents[1]
TABLERO = str(RAIZ / "app" / "tablero.py")

pytestmark = pytest.mark.skipif(not (RAIZ / "data" / "processed" / "ciclos.parquet").exists(),
                                reason="faltan los datos procesados (python -m src.pipeline)")


def correr(**valores):
    at = AppTest.from_file(TABLERO, default_timeout=60)
    at.run()
    for clave, valor in valores.items():
        widget = {"camiones": at.multiselect[0], "palas": at.multiselect[1], "periodo": at.date_input[0]}[clave]
        widget.set_value(valor)
    if valores:
        at.run()
    return at


def test_tablero_sin_filtros():
    at = correr()
    assert not at.exception
    assert len(at.tabs) == 5
    assert at.metric[0].label == "Toneladas registradas"


def test_tablero_con_un_camion_y_un_equipo():
    at = correr(camiones=["CA03"], palas=["FR01"])
    assert not at.exception


def test_tablero_un_solo_dia():
    at = correr(periodo=(dt.date(2026, 8, 20), dt.date(2026, 8, 20)))
    assert not at.exception


def test_tablero_sin_resultados():
    at = correr(camiones=["CA03"], periodo=(dt.date(2026, 9, 14), dt.date(2026, 9, 14)), palas=["CF06"])
    assert not at.exception


@pytest.mark.parametrize("periodo, camion, equipo", [
    (dt.date(2026, 9, 9), "CA24", "PH03"),
    (dt.date(2026, 8, 15), "CA03", "CF02"),
    (dt.date(2026, 8, 15), "CA01", "FR01"),
])
def test_tablero_filtros_con_pocos_datos(periodo, camion, equipo):
    at = correr(camiones=[camion], palas=[equipo], periodo=(periodo, periodo))
    assert not at.exception
    assert not any("nan" in m.value for m in at.metric)


def test_texto_con_diferencia_negativa():
    at = correr(palas=["FR01"])
    assert not at.exception
    texto = " ".join(m.value for m in at.markdown)
    assert "t menos" in texto and "-8," not in texto
