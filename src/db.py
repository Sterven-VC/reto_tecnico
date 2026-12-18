import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine


def crear_engine(timeout_s: int = 120) -> Engine:
    # Conexión de solo lectura a través del túnel SSH (ver README)
    load_dotenv()
    url = URL.create(
        drivername="postgresql+psycopg2",
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        database=os.environ["DB_NAME"],
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )
    opciones = f"-c default_transaction_read_only=on -c statement_timeout={timeout_s * 1000}"
    return create_engine(url, connect_args={"options": opciones})
