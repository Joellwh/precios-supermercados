"""Carga el dólar mayorista del BCRA desde un archivo bajado a mano.

    python -m src.dolar archivo.json [--datos carpeta]

El BCRA bloquea las consultas hechas desde Python, así que el archivo se guarda
desde el navegador, una vez por mes, con este link:

    https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/5?desde=2026-11-01&limit=1000

Trae la serie completa desde el mes anterior al primer día de precios, y
reemplaza entera a la tabla `crudo.dolar` de `datos/precios.duckdb`.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import duckdb

from src.carga import abrir_base

MAYORISTA = 5  # Variable del BCRA: tipo de cambio mayorista de referencia.


def leer_dolar(contenido: bytes) -> list[tuple[date, float]]:
    """Cotizaciones de la respuesta del BCRA. Falla si no es la serie o está incompleta."""
    try:
        respuesta = json.loads(contenido)
        total = respuesta["metadata"]["resultset"]["count"]
        series = {r["idVariable"]: r["detalle"] for r in respuesta["results"]}
        filas = [(date.fromisoformat(d["fecha"]), d["valor"]) for d in series[MAYORISTA]]
    except (ValueError, KeyError, TypeError) as causa:
        raise ValueError("el archivo no es la respuesta del BCRA con el mayorista") from causa
    if not filas or len(filas) != total:
        raise ValueError(f"el archivo trae {len(filas)} cotizaciones de {total}")
    return filas


def reemplazar(con: duckdb.DuckDBPyConnection, filas: list[tuple[date, float]]) -> None:
    """Reemplaza la serie entera, salvo que la nueva sea más corta o más vieja."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.dolar (
            fecha DATE PRIMARY KEY, valor DOUBLE NOT NULL CHECK (valor > 0))""")
    medir = "SELECT count(*), max(fecha) FROM crudo.dolar"
    con.execute("BEGIN")
    try:
        antes = con.execute(medir).fetchone()
        con.execute("TRUNCATE crudo.dolar")
        con.executemany("INSERT INTO crudo.dolar VALUES (?, ?)", filas)
        ahora = con.execute(medir).fetchone()
        if antes[0] and (ahora[0] < antes[0] or ahora[1] < antes[1]):
            raise ValueError(
                f"trae {ahora[0]} días hasta {ahora[1]}, y ya había {antes[0]} hasta {antes[1]}"
            )
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga el dólar mayorista del BCRA.")
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--datos", type=Path, default=Path("data"))
    args = parser.parse_args(argumentos)
    try:
        filas = leer_dolar(args.archivo.read_bytes())
        args.datos.mkdir(parents=True, exist_ok=True)
        with abrir_base(args.datos) as con:
            reemplazar(con, filas)
    except (OSError, ValueError, duckdb.Error) as causa:
        print(f"dólar: ERROR, {causa}")
        return 1
    ultima, valor = max(filas)
    print(f"dólar: {len(filas)} días cargados, el último es {ultima} a {valor}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
