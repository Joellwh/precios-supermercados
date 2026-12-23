"""Carga los días de SEPA: del zip original a Parquet, con un registro de cada intento.

    python -m src.carga [fecha ...] [--datos carpeta] [--maximo N]

Sin fechas, carga los días que faltan: los que están en las releases del repo o
en `datos/raw` y todavía no se cargaron bien. Con fechas, vuelve a cargar esas.

Cada día son tres Parquet en `datos/crudo` (ver `src.conversion`). Repetir una
carga reemplaza los archivos de ese día, así que nunca lo duplica. Se convierte
en una carpeta aparte y se reemplaza recién si pasó los controles: una carga que
falla deja intacto lo que había.

En `datos/precios.duckdb`, el esquema `crudo` tiene la tabla `cargas`, con una
fila por intento, y las vistas `productos`, `sucursales` y `archivos`, que
muestran solo los días cargados sin error.
"""

import argparse
import json
import re
import sys
import tempfile
import time
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb

from src.conversion import convertir_dia
from src.descarga import bajar_y_controlar, controlar_zip, nombre_del_archivo
from src.sepa import leer

URL_RELEASES = "https://api.github.com/repos/Joellwh/precios-supermercados/releases?per_page=100"
NOMBRE_ZIP = re.compile(r"sepa_(\d{4}-\d{2}-\d{2})\.zip")
TABLAS = ("productos", "sucursales", "archivos")


def zips_en_releases(respuesta: list[dict]) -> dict[date, str]:
    """De la respuesta de la API de GitHub, el link de descarga de cada día."""
    return {
        date.fromisoformat(nombre.group(1)): adjunto["browser_download_url"]
        for release in respuesta
        for adjunto in release["assets"]
        if (nombre := NOMBRE_ZIP.fullmatch(adjunto["name"]))
    }


def zips_locales(carpeta: Path) -> set[date]:
    return {
        date.fromisoformat(nombre.group(1))
        for ruta in carpeta.glob("sepa_*.zip")
        if (nombre := NOMBRE_ZIP.fullmatch(ruta.name))
    }


def abrir_base(datos: Path) -> duckdb.DuckDBPyConnection:
    """Abre `precios.duckdb` y crea la tabla de control si no existe."""
    con = duckdb.connect(str(datos / "precios.duckdb"))
    con.execute("CREATE SCHEMA IF NOT EXISTS crudo")
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.cargas (
            fecha DATE NOT NULL,
            inicio TIMESTAMPTZ NOT NULL,
            segundos DOUBLE NOT NULL,
            resultado VARCHAR NOT NULL CHECK (resultado IN ('ok', 'error')),
            detalle VARCHAR,
            comercios INTEGER,
            filas BIGINT,
            filas_ilegibles BIGINT)""")
    return con


def crear_vistas(con: duckdb.DuckDBPyConnection, crudo: Path) -> None:
    """Vistas sobre los Parquet, solo con los días que se cargaron bien."""
    for tabla in TABLAS:
        con.execute(f"""
            CREATE OR REPLACE VIEW crudo.{tabla} AS
            SELECT * FROM read_parquet('{crudo.resolve().as_posix()}/{tabla}_*.parquet')
            WHERE fecha IN (SELECT fecha FROM crudo.cargas WHERE resultado = 'ok')""")


def controlar_dia(con: duckdb.DuckDBPyConnection, carpeta: Path, fecha: date) -> tuple:
    """Controla un día recién convertido. Devuelve comercios, filas y filas ilegibles."""
    comercios, declaradas, ilegibles = con.execute(f"""
        SELECT count(*), sum(filas), sum(filas_ilegibles) FROM (
            SELECT DISTINCT id_comercio, filas, filas_ilegibles
            FROM '{(carpeta / f"archivos_{fecha}.parquet").as_posix()}')""").fetchone()
    filas = con.execute(
        f"SELECT count(*) FROM '{(carpeta / f'productos_{fecha}.parquet').as_posix()}'"
    ).fetchone()[0]
    if not filas:
        raise ValueError("el día no trae ningún producto")
    if filas != declaradas:
        raise ValueError(f"hay {filas} productos y los archivos suman {declaradas}")
    return comercios, filas, ilegibles


def cargar_dia(
    con: duckdb.DuckDBPyConnection, fecha: date, obtener: Callable[[date], Path], crudo: Path
) -> str | None:
    """Carga un día y anota el intento en `crudo.cargas`. Devuelve el error, si hubo."""
    inicio, reloj = datetime.now(UTC), time.monotonic()
    error, medidas = None, (None, None, None)
    try:
        zip_del_dia = obtener(fecha)
        crudo.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="nuevo_", dir=crudo) as temporal:
            convertir_dia(zip_del_dia, Path(temporal))
            medidas = controlar_dia(con, Path(temporal), fecha)
            for tabla in TABLAS:
                archivo = f"{tabla}_{fecha}.parquet"
                (Path(temporal) / archivo).replace(crudo / archivo)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, duckdb.Error) as causa:
        error = f"{type(causa).__name__}: {causa}"
    con.execute(
        "INSERT INTO crudo.cargas VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            fecha,
            inicio,
            round(time.monotonic() - reloj, 1),
            "error" if error else "ok",
            error,
            *medidas,
        ],
    )
    return error


def dias_cargados(con: duckdb.DuckDBPyConnection) -> set[date]:
    filas = con.execute("SELECT fecha FROM crudo.cargas WHERE resultado = 'ok'").fetchall()
    return {fecha for (fecha,) in filas}


def fuente_de_zips(raw: Path) -> tuple[set[date], Callable[[date], Path]]:
    """Qué días hay, entre la PC y las releases, y la función que consigue el zip de uno."""
    raw.mkdir(parents=True, exist_ok=True)
    try:
        en_releases = zips_en_releases(json.loads(leer(URL_RELEASES)))
    except OSError as error:
        print(f"No se pudieron consultar las releases, se usa solo {raw}: {error}")
        en_releases = {}

    def obtener(fecha: date) -> Path:
        """El zip de la PC si está sano; si no, el de la release."""
        ruta = raw / nombre_del_archivo(fecha)
        if ruta.exists():
            controlar_zip(ruta, fecha)
            return ruta
        if fecha not in en_releases:
            raise ValueError("no está en las releases ni en la PC")
        return bajar_y_controlar(en_releases[fecha], fecha, raw)

    return zips_locales(raw) | set(en_releases), obtener


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga los días de SEPA que faltan.")
    parser.add_argument("fechas", nargs="*", type=date.fromisoformat, help="volver a cargar estas")
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--maximo", type=int, help="cargar como mucho esta cantidad")
    args = parser.parse_args(argumentos)

    crudo = args.datos / "crudo"
    disponibles, obtener = fuente_de_zips(args.datos / "raw")
    con = abrir_base(args.datos)
    pendientes = args.fechas or sorted(disponibles - dias_cargados(con))
    errores = 0
    for fecha in pendientes[: args.maximo]:
        error = cargar_dia(con, fecha, obtener, crudo)
        errores += error is not None
        print(f"{fecha}: {f'ERROR, {error}' if error else 'cargado'}", flush=True)
    if any(crudo.glob("productos_*.parquet")):
        crear_vistas(con, crudo)
    con.close()
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
