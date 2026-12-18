from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
PROCESADOS = RAIZ / "data" / "processed"

COTA_MIN, COTA_MAX = 300, 1200


def normalizar_camion(serie: pd.Series) -> pd.Series:
    # En telemetría viene como CA-01 y en ciclos como CA01
    return serie.str.replace("-", "", regex=False).str.strip().str.upper()


def cargar_ciclos(ruta: Path | None = None) -> pd.DataFrame:
    df = pd.read_parquet(ruta or RAW / "ciclos.parquet")
    df["camion"] = normalizar_camion(df["camion"])
    return df.sort_values(["camion", "llega_carguio"]).reset_index(drop=True)


def limpiar_telemetria(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["camion"] = normalizar_camion(df["camion"])
    df.loc[df["caudal"] < 0, "caudal"] = np.nan
    df.loc[(df["cota"] < COTA_MIN) | (df["cota"] > COTA_MAX), "cota"] = np.nan
    return df.sort_values(["camion", "fecha_hora"]).reset_index(drop=True)
