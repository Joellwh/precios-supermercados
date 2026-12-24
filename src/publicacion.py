"""Publica en MotherDuck lo que usan los modelos de dbt.

    python -m src.publicacion [--datos carpeta] [--destino base] [--saltear fecha ...]

Un día crudo no entra en el plan gratuito, así que se publican *vigencias*: una
fila por cada período en que el precio de un producto no cambió en una sucursal
(D-008). Los días se publican en orden, y cada uno en una sola transacción: si
algo falla, la nube queda como estaba. Un día ya publicado no se repite. Si falta
uno en el medio, se frena ahí: después ya no se podría agregar. `--saltear` sigue
sin ese día, cuando se sabe que no se va a recuperar.

En el esquema `crudo` del destino quedan:
- `vigencias`: `hasta` vacío quiere decir que el precio estaba en el último
  archivo de su comercio. `sin_dato` son los días que el producto faltó en el medio.
- `catalogo_productos` y `catalogo_sucursales`: la última descripción de cada uno.
- `archivos`: los archivos de cada día. `informo` dice si se usó para las vigencias.
- `publicaciones`: una fila por día publicado.
- `ipc` y `dolar`: copia de las tablas de la PC, si están.

El destino es `md:precios_supermercados`, con el token en la variable de entorno
MOTHERDUCK_TOKEN, o un archivo de DuckDB para probar.
"""

import argparse
import os
import sys
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb

from src.carga import abrir_base, cargar_dia, dias_cargados, fuente_de_zips
from src.perfilado import DIAS_PARA_CONGELADO, FILTRO

DESTINO = "md:precios_supermercados"

# La historia arranca acá. Con el destino vacío no se empieza por otro día,
# porque los anteriores ya no se podrían agregar.
PRIMER_DIA = date(2026, 12, 2)

# Un producto que falta menos de estos días y vuelve al mismo precio sigue en la
# misma vigencia (D-012). Cuentan solo los días en que su comercio informó.
DIAS_PARA_CERRAR = 7

CLAVE = "id_comercio, id_bandera, id_sucursal, ean"
CATALOGOS = {
    "catalogo_productos": "id_comercio, ean",
    "catalogo_sucursales": "id_comercio, id_bandera, id_sucursal",
}


def conectar(destino: str, temporal: Path) -> duckdb.DuckDBPyConnection:
    """Conecta con el destino y crea las tablas que falten."""
    if destino.startswith("md:") and not os.environ.get("MOTHERDUCK_TOKEN"):
        raise ValueError("falta el token de MotherDuck en la variable MOTHERDUCK_TOKEN")
    con = duckdb.connect(
        destino, config={"memory_limit": "900MB", "temp_directory": str(temporal), "threads": 4}
    )
    con.execute("SET preserve_insertion_order = false")
    con.execute("CREATE SCHEMA IF NOT EXISTS crudo")
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.vigencias (
            id_comercio INTEGER, id_bandera INTEGER, id_sucursal INTEGER, ean BIGINT,
            precio_lista DOUBLE, precio_promo DOUBLE, desde DATE, hasta DATE, sin_dato DATE[])""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.catalogo_productos (
            id_comercio INTEGER, ean BIGINT, descripcion VARCHAR, marca VARCHAR,
            cantidad_presentacion VARCHAR, unidad_medida_presentacion VARCHAR)""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.catalogo_sucursales (
            id_comercio INTEGER, id_bandera INTEGER, id_sucursal INTEGER, nombre VARCHAR,
            tipo VARCHAR, latitud DOUBLE, longitud DOUBLE, localidad VARCHAR, provincia VARCHAR)""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.archivos (
            fecha DATE, id_comercio INTEGER, id_bandera INTEGER, razon_social VARCHAR,
            bandera VARCHAR, actualizado DATE, sucursales_unidas INTEGER, filas BIGINT,
            filas_ilegibles BIGINT, informo BOOLEAN)""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS crudo.publicaciones (
            fecha DATE, inicio TIMESTAMPTZ, segundos DOUBLE, precios BIGINT,
            nuevas BIGINT, reabiertas BIGINT, cerradas BIGINT)""")
    return con


def ultimo_publicado(con: duckdb.DuckDBPyConnection) -> date | None:
    return con.execute("SELECT max(fecha) FROM crudo.publicaciones").fetchone()[0]


def preparar_dia(con: duckdb.DuckDBPyConnection, crudo: Path, fecha: date) -> None:
    """Deja en tablas temporales, en esta máquina, los datos del día ya filtrados."""
    productos, sucursales, archivos = (
        f"read_parquet('{(crudo / f'{tabla}_{fecha}.parquet').as_posix()}')"
        for tabla in ("productos", "sucursales", "archivos")
    )
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE hoy AS
        SELECT id_comercio, id_bandera, id_sucursal, CAST(id_producto AS BIGINT) AS ean,
               min(precio_lista) AS precio_lista,
               min(precio_unitario_promo1) FILTER (
                   precio_unitario_promo1 > 0 AND precio_unitario_promo1 < precio_lista
               ) AS precio_promo
        FROM {productos}
        WHERE {FILTRO} AND id_comercio NOT IN (
            SELECT id_comercio FROM {archivos}
            WHERE fecha - actualizado > {DIAS_PARA_CONGELADO})
        GROUP BY ALL""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE archivos_hoy AS
        SELECT *, id_comercio IN (SELECT id_comercio FROM hoy) AS informo FROM {archivos}""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE catalogo_productos_hoy AS
        SELECT id_comercio, ean, unnest(fila) FROM (
            SELECT id_comercio, CAST(id_producto AS BIGINT) AS ean, arg_min(
                       {{'descripcion': descripcion, 'marca': marca,
                         'cantidad_presentacion': cantidad_presentacion,
                         'unidad_medida_presentacion': unidad_medida_presentacion}},
                       (id_bandera, id_sucursal, id_producto)) AS fila
            FROM {productos} WHERE {FILTRO} GROUP BY ALL)""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE catalogo_sucursales_hoy AS
        SELECT DISTINCT ON (id_comercio, id_bandera, id_sucursal) * EXCLUDE (fecha)
        FROM {sucursales} ORDER BY ALL""")


def comparar_dia(con: duckdb.DuckDBPyConnection, fecha: date) -> None:
    """Crea `cambios`: qué vigencias se abren, se reabren o se cierran con los precios de `hoy`.

    De la nube baja solo lo comparable: las abiertas y, si no hay una abierta, la
    última cerrada hace menos de 7 días con datos de su comercio.
    """
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE informados AS
        SELECT id_comercio, max(fecha) AS ultimo,
               list(fecha ORDER BY fecha) AS dias,
               coalesce(list(fecha ORDER BY fecha DESC)[{DIAS_PARA_CERRAR}], min(fecha)) AS corte
        FROM (SELECT DISTINCT id_comercio, fecha FROM crudo.archivos
              WHERE informo AND fecha < DATE '{fecha}')
        WHERE id_comercio IN (SELECT id_comercio FROM hoy) GROUP BY 1""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE previas AS
        SELECT {CLAVE}, precio_lista, precio_promo, desde, hasta
        FROM crudo.vigencias JOIN informados USING (id_comercio)
        WHERE hasta IS NULL OR hasta >= corte""")
    con.execute(f"""
        DELETE FROM previas USING (
            SELECT {CLAVE}, max(desde) AS ultima FROM previas GROUP BY ALL HAVING count(*) > 1
        ) AS repetida
        WHERE ({", ".join(f"previas.{c}" for c in CLAVE.split(", "))})
            = ({", ".join(f"repetida.{c}" for c in CLAVE.split(", "))})
          AND previas.desde < repetida.ultima""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE cambios AS
        WITH cruce AS (
            SELECT {CLAVE}, p.desde, p.hasta, h.precio_lista, h.precio_promo,
                   p.desde IS NOT NULL AS estaba, h.precio_lista IS NOT NULL AS esta,
                   estaba AND esta AND p.precio_lista = h.precio_lista
                       AND p.precio_promo IS NOT DISTINCT FROM h.precio_promo AS igual
            FROM previas AS p FULL JOIN hoy AS h USING ({CLAVE})
        )
        SELECT 'nueva' AS accion, * EXCLUDE (estaba, esta, igual) FROM cruce
        WHERE esta AND NOT igual
        UNION ALL
        SELECT 'reabierta', * EXCLUDE (estaba, esta, igual) FROM cruce
        WHERE igual AND hasta IS NOT NULL
        UNION ALL
        SELECT 'cerrada', * EXCLUDE (estaba, esta, igual) FROM cruce
        WHERE estaba AND hasta IS NULL AND NOT igual""")


def escribir_catalogo(con: duckdb.DuckDBPyConnection, tabla: str) -> None:
    """Reemplaza en la nube solo las filas nuevas o distintas."""
    clave = CATALOGOS[tabla]
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE distintas AS
        FROM {tabla}_hoy EXCEPT FROM crudo.{tabla}""")
    con.execute("BEGIN")
    con.execute(f"DELETE FROM crudo.{tabla} WHERE ({clave}) IN (SELECT ({clave}) FROM distintas)")
    con.execute(f"INSERT INTO crudo.{tabla} FROM distintas")
    con.execute("COMMIT")


def publicar_dia(con: duckdb.DuckDBPyConnection, crudo: Path, fecha: date) -> tuple:
    """Publica un día. Devuelve cuántas vigencias se abrieron, reabrieron y cerraron."""
    ultimo = ultimo_publicado(con)
    if ultimo and fecha <= ultimo:
        raise ValueError(f"los días van en orden, y ya está publicado hasta el {ultimo}")
    if not ultimo and fecha != PRIMER_DIA:
        raise ValueError(f"no hay nada publicado: hay que empezar por el {PRIMER_DIA}")
    inicio, reloj = datetime.now(UTC), time.monotonic()
    preparar_dia(con, crudo, fecha)
    comparar_dia(con, fecha)
    for tabla in CATALOGOS:
        escribir_catalogo(con, tabla)
    precios = con.execute("SELECT count(*) FROM hoy").fetchone()[0]
    cantidades = con.execute("""
        SELECT count(*) FILTER (accion = 'nueva'), count(*) FILTER (accion = 'reabierta'),
               count(*) FILTER (accion = 'cerrada') FROM cambios""").fetchone()
    misma = " AND ".join(f"v.{c} = c.{c}" for c in [*CLAVE.split(", "), "desde"])
    con.execute("BEGIN")
    try:
        con.execute(f"""
            UPDATE crudo.vigencias AS v SET hasta = c.ultimo
            FROM (FROM cambios JOIN informados USING (id_comercio) WHERE accion = 'cerrada') AS c
            WHERE {misma}""")
        con.execute(f"""
            UPDATE crudo.vigencias AS v SET hasta = NULL, sin_dato = list_concat(
                v.sin_dato, list_filter(c.dias, lambda dia: dia > c.hasta))
            FROM (FROM cambios JOIN informados USING (id_comercio) WHERE accion = 'reabierta') AS c
            WHERE {misma}""")
        con.execute(f"""
            INSERT INTO crudo.vigencias
            SELECT {CLAVE}, precio_lista, precio_promo, DATE '{fecha}', NULL, []
            FROM cambios WHERE accion = 'nueva' ORDER BY ALL""")
        con.execute("INSERT INTO crudo.archivos FROM archivos_hoy")
        abiertas = con.execute("""
            SELECT count(*) FROM crudo.vigencias WHERE hasta IS NULL
            AND id_comercio IN (SELECT id_comercio FROM archivos_hoy WHERE informo)""").fetchone()[
            0
        ]
        if not precios or abiertas != precios:
            raise ValueError(f"quedarían {abiertas} vigencias abiertas y el día trae {precios}")
        con.execute(
            "INSERT INTO crudo.publicaciones VALUES (?, ?, ?, ?, ?, ?, ?)",
            [fecha, inicio, round(time.monotonic() - reloj, 1), precios, *cantidades],
        )
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    return cantidades


def copiar_series(con: duckdb.DuckDBPyConnection, base: Path) -> list[str]:
    """Copia `ipc` y `dolar` desde la base de la PC, salvo que haya más filas publicadas."""
    copiadas = []
    con.execute(f"ATTACH '{base.as_posix()}' AS pc (READ_ONLY)")
    for (tabla,) in con.execute("""
        SELECT table_name FROM duckdb_tables() WHERE database_name = 'pc'
        AND schema_name = 'crudo' AND table_name IN ('ipc', 'dolar') ORDER BY 1""").fetchall():
        con.execute(f"CREATE OR REPLACE TEMP TABLE serie AS FROM pc.crudo.{tabla}")
        con.execute(f"CREATE TABLE IF NOT EXISTS crudo.{tabla} AS FROM serie LIMIT 0")
        nuevas, publicadas = con.execute(
            f"SELECT (SELECT count(*) FROM serie), (SELECT count(*) FROM crudo.{tabla})"
        ).fetchone()
        if nuevas < publicadas:
            raise ValueError(f"{tabla} tiene {nuevas} filas y ya había {publicadas} publicadas")
        con.execute("BEGIN")
        con.execute(f"DELETE FROM crudo.{tabla}")
        con.execute(f"INSERT INTO crudo.{tabla} FROM serie")
        con.execute("COMMIT")
        copiadas.append(tabla)
    con.execute("DETACH pc")
    return copiadas


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publica en MotherDuck los días que faltan.")
    parser.add_argument("--datos", type=Path, default=Path("data"))
    parser.add_argument("--destino", default=DESTINO)
    parser.add_argument(
        "--saltear",
        nargs="+",
        default=[],
        type=date.fromisoformat,
        help="días que faltan y no se van a recuperar",
    )
    args = parser.parse_args(argumentos)
    crudo = args.datos / "crudo"
    crudo.mkdir(parents=True, exist_ok=True)
    try:
        con = conectar(args.destino, args.datos / "temporal")
        ultimo = ultimo_publicado(con)
        disponibles, obtener = fuente_de_zips(args.datos / "raw")
        base = abrir_base(args.datos)
        cargados = dias_cargados(base)
        esperado = ultimo + timedelta(days=1) if ultimo else PRIMER_DIA
        faltante = None
        for fecha in sorted(f for f in disponibles | cargados if f >= esperado):
            while esperado < fecha and esperado in args.saltear:
                esperado += timedelta(days=1)
            if esperado < fecha:
                faltante = esperado
                break
            if fecha not in cargados and (error := cargar_dia(base, fecha, obtener, crudo)):
                raise ValueError(f"no se pudo cargar el {fecha}: {error}")
            nuevas, reabiertas, cerradas = publicar_dia(con, crudo, fecha)
            print(f"{fecha}: {nuevas} nuevas, {reabiertas} reabiertas, {cerradas} cerradas")
            esperado = fecha + timedelta(days=1)
        base.close()
        for tabla in copiar_series(con, args.datos / "precios.duckdb"):
            print(f"{tabla}: copiado")
        con.close()
        if faltante:
            raise ValueError(
                f"falta el {faltante} y hay días posteriores: no se publicaron, porque después "
                f"ese día no se podría agregar. Si no se va a recuperar: --saltear {faltante}"
            )
    except (OSError, ValueError, duckdb.Error) as causa:
        print(f"ERROR, {causa}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
