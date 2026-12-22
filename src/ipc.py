"""Carga el IPC del INDEC, por categoría y región, para comparar con el índice propio.

    python -m src.ipc [--datos carpeta]

El INDEC publica la serie completa cada mes, así que se baja entera y reemplaza
a la anterior en una sola transacción: o queda toda la nueva, o queda la que
había. Si llega más corta o más vieja que la guardada, se rechaza.

Quedan en el esquema `crudo` de `datos/precios.duckdb`: la tabla `ipc` y
`cargas_ipc`, con una fila por intento.
"""

import argparse
import csv
import io
import sys
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb

from src.carga import abrir_base
from src.sepa import leer

URL_IPC = "https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_aperturas.csv"
COLUMNAS_IPC = [
    "Codigo",
    "Descripcion_aperturas",
    "Clasificador",
    "Periodo",
    "Indice_IPC",
    "v_m_IPC",
    "v_i_a_IPC",
    "Region",
]
REGIONES = {"GBA", "Pampeana", "Noreste", "Noroeste", "Cuyo", "Patagonia"}
# Categorías que se comparan con el índice propio (requerimientos, sección 6).
CATEGORIAS = {
    "01.1.1",
    "01.1.4",
    "01.1.5",
    "01.1.8",
    "01.2.1",
    "01.2.2",
    "02.1",
    "05.6",
    "12.1",
}


def leer_ipc(contenido: bytes) -> list[tuple]:
    """Filas del CSV del INDEC: Latin-1, separado por `;`, con coma decimal y `NA` sin dato."""
    lector = csv.DictReader(io.StringIO(contenido.decode("latin-1")), delimiter=";")
    if lector.fieldnames != COLUMNAS_IPC:
        raise ValueError(f"cambiaron las columnas del IPC: {lector.fieldnames}")
    filas = [
        (
            f["Codigo"],
            f["Descripcion_aperturas"],
            date(int(f["Periodo"][:4]), int(f["Periodo"][4:]), 1),
            f["Region"],
            None if f["Indice_IPC"] == "NA" else float(f["Indice_IPC"].replace(",", ".")),
        )
        for f in lector
    ]
    ultimo = max((f[2] for f in filas), default=None)
    presentes = {(f[0], f[3]) for f in filas if f[2] == ultimo and f[4] is not None}
    faltan = {(c, r) for c in CATEGORIAS for r in REGIONES} - presentes
    if faltan:
        raise ValueError(f"faltan categorías del IPC en {ultimo}: {sorted(faltan)}")
    return filas


def bajar_ipc() -> list[tuple]:
    return leer_ipc(leer(URL_IPC))


def crear_tablas(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.ipc (
            codigo VARCHAR, descripcion VARCHAR, periodo DATE, region VARCHAR, indice DOUBLE,
            PRIMARY KEY (codigo, periodo, region))""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.cargas_ipc (
            inicio TIMESTAMPTZ NOT NULL,
            segundos DOUBLE NOT NULL,
            resultado VARCHAR NOT NULL CHECK (resultado IN ('ok', 'error')),
            detalle VARCHAR,
            filas BIGINT,
            ultimo_mes DATE)""")


def reemplazar(con: duckdb.DuckDBPyConnection, filas: list[tuple]) -> tuple:
    """Reemplaza la serie entera. Devuelve cuántas filas quedaron y el último mes."""
    medir = "SELECT count(*), max(periodo) FROM crudo.ipc"
    con.execute("BEGIN")
    try:
        antes = con.execute(medir).fetchone()
        con.execute("TRUNCATE crudo.ipc")
        con.executemany("INSERT INTO crudo.ipc VALUES (?, ?, ?, ?, ?)", filas)
        ahora = con.execute(medir).fetchone()
        if antes[0] and (ahora[0] < antes[0] or ahora[1] < antes[1]):
            raise ValueError(f"llegó más corta o más vieja: {ahora}, y había {antes}")
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    return ahora


def cargar_ipc(con: duckdb.DuckDBPyConnection, bajar: Callable[[], list[tuple]]) -> str | None:
    """Baja y reemplaza la serie, y anota el intento. Devuelve el error, si hubo."""
    inicio, reloj = datetime.now(UTC), time.monotonic()
    error, medidas = None, (None, None)
    try:
        medidas = reemplazar(con, bajar())
    except (OSError, ValueError, duckdb.Error) as causa:
        error = f"{type(causa).__name__}: {causa}"
    segundos = round(time.monotonic() - reloj, 1)
    con.execute(
        "INSERT INTO crudo.cargas_ipc VALUES (?, ?, ?, ?, ?, ?)",
        [inicio, segundos, "error" if error else "ok", error, *medidas],
    )
    return error


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga el IPC del INDEC.")
    parser.add_argument("--datos", type=Path, default=Path("data"))
    args = parser.parse_args(argumentos)
    args.datos.mkdir(parents=True, exist_ok=True)
    con = abrir_base(args.datos)
    crear_tablas(con)
    error = cargar_ipc(con, bajar_ipc)
    con.close()
    print(f"IPC: {f'ERROR, {error}' if error else 'cargado'}")
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
