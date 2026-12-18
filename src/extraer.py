import time

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from sqlalchemy import text

from src.datos import RAIZ, RAW
from src.db import crear_engine

TABLAS = ["ciclos", "telemetria"]
FILAS_POR_BLOQUE = 200_000


def extraer_tabla(engine, tabla: str) -> None:
    archivo = RAW / f"{tabla}.parquet"
    inicio = time.time()

    with engine.connect() as con:
        total = con.execute(text(f"SELECT count(*) FROM public.{tabla}")).scalar()
        print(f"{tabla}: {total:,} filas en el servidor")

        con = con.execution_options(stream_results=True)
        bloques = pd.read_sql(text(f"SELECT * FROM public.{tabla}"), con, chunksize=FILAS_POR_BLOQUE)

        escritor = None
        escritas = 0
        try:
            for bloque in bloques:
                tabla_arrow = pa.Table.from_pandas(bloque, preserve_index=False)
                if escritor is None:
                    esquema = tabla_arrow.schema
                    escritor = pq.ParquetWriter(archivo, esquema, compression="zstd")
                else:
                    tabla_arrow = tabla_arrow.cast(esquema)
                escritor.write_table(tabla_arrow)
                escritas += len(bloque)
                print(f"  {escritas:,} / {total:,}", end="\r")
        finally:
            if escritor is not None:
                escritor.close()

    mb = archivo.stat().st_size / 1e6
    print(f"  {escritas:,} filas -> {archivo.relative_to(RAIZ)} ({mb:.1f} MB, {time.time() - inicio:.0f} s)")
    if escritas != total:
        raise RuntimeError(f"{tabla}: se escribieron {escritas} filas y el servidor tiene {total}")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    engine = crear_engine(timeout_s=0)
    for tabla in TABLAS:
        extraer_tabla(engine, tabla)
    print("Extracción completa.")


if __name__ == "__main__":
    main()
