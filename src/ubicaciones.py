"""Averigua en qué provincia y partido está cada sucursal, según sus coordenadas.

    python -m src.ubicaciones [--datos carpeta] [--destino base]

Usa la API Georef del Estado (D-009). Guarda una fila por par de coordenadas en
`crudo.ubicaciones` del destino, y en cada corrida consulta solo las que faltan:
una sucursal nueva, o una a la que le cambiaron las coordenadas.

Las coordenadas se consultan con signo negativo, porque toda la Argentina está al
sur y al oeste: hay una sucursal cargada con la longitud sin el signo menos.
"""

import argparse
import json
import sys
import urllib.request
from collections.abc import Callable
from pathlib import Path

import duckdb

from src.publicacion import DESTINO, conectar

URL_GEOREF = "https://apis.datos.gob.ar/georef/api/ubicacion"
ESPERA_SEGUNDOS = 60
POR_PEDIDO = 500

Coordenadas = tuple[float, float]


def consultar(coordenadas: list[Coordenadas]) -> dict:
    """La respuesta de Georef para una lista de pares (latitud, longitud)."""
    cuerpo = {"ubicaciones": [{"lat": lat, "lon": lon} for lat, lon in coordenadas]}
    pedido = urllib.request.Request(
        URL_GEOREF, json.dumps(cuerpo).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(pedido, timeout=ESPERA_SEGUNDOS) as respuesta:
        return json.load(respuesta)


def leer_ubicaciones(coordenadas: list[Coordenadas], respuesta: dict) -> list[tuple]:
    """Filas para `crudo.ubicaciones`. Las que caen fuera del país no se incluyen."""
    resultados = respuesta["resultados"]
    if len(resultados) != len(coordenadas):
        raise ValueError(f"se pidieron {len(coordenadas)} ubicaciones y llegaron {len(resultados)}")
    filas = []
    for (lat, lon), resultado in zip(coordenadas, resultados, strict=True):
        ubicacion = resultado["ubicacion"]
        if (ubicacion["lat"], ubicacion["lon"]) != (lat, lon):
            raise ValueError("las ubicaciones llegaron en otro orden")
        if ubicacion["provincia"]["id"]:
            provincia, partido = ubicacion["provincia"], ubicacion["departamento"]
            filas.append(
                (lat, lon, provincia["id"], provincia["nombre"], partido["id"], partido["nombre"])
            )
    return filas


def ubicar_pendientes(
    con: duckdb.DuckDBPyConnection, consultar: Callable[[list[Coordenadas]], dict] = consultar
) -> tuple[int, int]:
    """Ubica las coordenadas nuevas. Devuelve cuántas ubicó y cuántas no se pudieron."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.ubicaciones (
            latitud DOUBLE, longitud DOUBLE, id_provincia VARCHAR, provincia VARCHAR,
            id_partido VARCHAR, partido VARCHAR)""")
    pendientes = con.execute("""
        SELECT DISTINCT -abs(latitud) AS latitud, -abs(longitud) AS longitud
        FROM crudo.catalogo_sucursales
        WHERE latitud IS NOT NULL AND longitud IS NOT NULL
        EXCEPT SELECT latitud, longitud FROM crudo.ubicaciones ORDER BY ALL""").fetchall()
    ubicadas = 0
    for inicio in range(0, len(pendientes), POR_PEDIDO):
        tanda = pendientes[inicio : inicio + POR_PEDIDO]
        filas = leer_ubicaciones(tanda, consultar(tanda))
        if filas:
            valores = ", ".join(["(?, ?, ?, ?, ?, ?)"] * len(filas))
            con.execute(
                f"INSERT INTO crudo.ubicaciones VALUES {valores}",
                [valor for fila in filas for valor in fila],
            )
        ubicadas += len(filas)
    return ubicadas, len(pendientes) - ubicadas


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ubica las sucursales nuevas con Georef.")
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--destino", default=DESTINO)
    args = parser.parse_args(argumentos)
    try:
        con = conectar(args.destino, args.datos / "temporal")
        ubicadas, sin_ubicar = ubicar_pendientes(con)
        con.close()
    except (OSError, ValueError, KeyError, duckdb.Error) as causa:
        print(f"ERROR, {causa}")
        return 1
    print(f"{ubicadas} ubicaciones nuevas, {sin_ubicar} que Georef no pudo ubicar")
    return 0


if __name__ == "__main__":
    sys.exit(main())
