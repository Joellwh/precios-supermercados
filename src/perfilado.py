"""Funciones para revisar la calidad de los datos de SEPA (notebook de la Fase 2).

Trabajan sobre los Parquet que arma `src.conversion`. La pieza central es la
*historia*: una fila por producto y sucursal, con una lista de precios de lista,
uno por día (NULL si ese día no está). Se arma una sola vez y el resto de los
análisis la leen, en lugar de volver a cruzar más de 100 millones de filas.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import duckdb

# R1: comercios de SEPA que no son supermercados.
NO_SUPERMERCADOS = (3, 4, 23, 24)

# Un comercio cuyo archivo se generó hace más de estos días está congelado: repite
# precios viejos y se trata como si no hubiera informado (D-011).
DIAS_PARA_CONGELADO = 7

# Un producto vendible: supermercado, con EAN y precio mayor que cero.
FILTRO = f"""id_comercio NOT IN {NO_SUPERMERCADOS} AND ean = '1' AND precio_lista > 0
             AND TRY_CAST(id_producto AS BIGINT) IS NOT NULL"""


def conectar(temporal: Path, memoria: str = "500MB", hilos: int = 4) -> duckdb.DuckDBPyConnection:
    """Conexión en memoria con tope: lo que no entra se escribe en `temporal`."""
    temporal.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(
        config={"memory_limit": memoria, "threads": hilos, "temp_directory": str(temporal)}
    )
    con.execute("SET preserve_insertion_order = false")
    return con


def fechas_disponibles(carpeta: Path) -> list[date]:
    return sorted(
        date.fromisoformat(p.stem.removeprefix("productos_"))
        for p in carpeta.glob("productos_*.parquet")
    )


def comercios_congelados(con: duckdb.DuckDBPyConnection, archivos: str) -> list[int]:
    """Comercios que en su última entrega mandaron un archivo viejo."""
    filas = con.execute(f"""
        SELECT id_comercio FROM {archivos} GROUP BY 1
        HAVING max(fecha) - max(actualizado) > {DIAS_PARA_CONGELADO} ORDER BY 1""").fetchall()
    return [comercio for (comercio,) in filas]


def armar_historia(con: duckdb.DuckDBPyConnection, carpeta: Path, destino: Path) -> None:
    """Escribe un Parquet por comercio con la historia de precios de cada producto y sucursal.

    Va de a un comercio para que entre en memoria. Si un producto viene repetido
    en la misma sucursal, se queda con el precio más bajo.
    """
    destino.mkdir(parents=True, exist_ok=True)
    origen = f"read_parquet('{carpeta.as_posix()}/productos_*.parquet')"
    precios = ", ".join(
        f"min(precio_lista) FILTER (fecha = DATE '{f}')" for f in fechas_disponibles(carpeta)
    )
    comercios = con.execute(
        f"SELECT DISTINCT id_comercio FROM {origen} WHERE id_comercio NOT IN {NO_SUPERMERCADOS}"
    ).fetchall()
    for (comercio,) in sorted(comercios):
        con.execute(f"""
            COPY (
                SELECT id_comercio, id_bandera, id_sucursal, CAST(id_producto AS BIGINT) AS ean,
                       [{precios}] AS precios
                FROM {origen} WHERE {FILTRO} AND id_comercio = {comercio} GROUP BY ALL
            ) TO '{(destino / f"historia_{comercio}.parquet").as_posix()}' (FORMAT parquet)""")


def crear_cambios(con: duckdb.DuckDBPyConnection, historia: str) -> None:
    """Crea la tabla `cambios`: cada vez que un precio difiere del último conocido.

    `dia` es la posición en la lista (empieza en 1). `volvio` dice si el precio
    anterior reaparece más adelante, o sea, si el cambio fue pasajero.
    """
    con.execute(f"""
        CREATE OR REPLACE TABLE cambios AS
        WITH con_cambios AS (
            SELECT id_comercio, id_bandera, id_sucursal, ean, precios
            FROM {historia} WHERE len(list_distinct(precios)) > 1
        ), largo AS (
            SELECT * EXCLUDE (precios), precios, unnest(precios) AS precio,
                   generate_subscripts(precios, 1) AS dia
            FROM con_cambios
        ), previo AS (
            SELECT *, lag(precio) OVER producto AS anterior, lag(dia) OVER producto AS dia_anterior
            FROM largo WHERE precio IS NOT NULL
            WINDOW producto AS (PARTITION BY id_comercio, id_bandera, id_sucursal, ean ORDER BY dia)
        )
        SELECT id_comercio, id_bandera, id_sucursal, ean, dia, dia_anterior, anterior, precio,
               list_contains(precios[dia + 1:], anterior) AS volvio
        FROM previo WHERE precio <> anterior""")


def crear_resumen_diario(con: duckdb.DuckDBPyConnection, historia: str, dias: int) -> None:
    """Crea la tabla `resumen`: por comercio y día, qué pasó con cada precio desde el día anterior.

    Un comercio que no informó alguno de los dos días no aparece: no es que
    todos sus productos se hayan dado de baja.
    """
    consultas = [
        f"""SELECT id_comercio, {d} AS dia,
                   count(*) FILTER (a IS NOT NULL AND h IS NOT NULL) AS presentes,
                   count(*) FILTER (h > a) AS subas, count(*) FILTER (h < a) AS bajas,
                   count(*) FILTER (a IS NULL AND h IS NOT NULL) AS altas,
                   count(*) FILTER (a IS NOT NULL AND h IS NULL) AS ausencias
            FROM (SELECT id_comercio, precios[{d - 1}] AS a, precios[{d}] AS h FROM {historia})
            GROUP BY 1 HAVING count(a) > 0 AND count(h) > 0"""
        for d in range(2, dias + 1)
    ]
    con.execute(f"CREATE OR REPLACE TABLE resumen AS {' UNION ALL '.join(consultas)}")


def crear_huecos(con: duckdb.DuckDBPyConnection, historia: str) -> None:
    """Crea la tabla `huecos`: cuántos productos faltaron N días seguidos y volvieron."""
    con.execute(f"""
        CREATE OR REPLACE TABLE huecos AS
        WITH presentes AS (
            SELECT id_comercio, unnest(precios) AS precio, generate_subscripts(precios, 1) AS dia,
                   n FROM (SELECT id_comercio, precios, row_number() OVER () AS n
                           FROM {historia} WHERE list_contains(list_transform(
                               precios, lambda p: p IS NULL), true))
        ), saltos AS (
            SELECT id_comercio, dia - lag(dia) OVER (PARTITION BY n ORDER BY dia) - 1 AS dias
            FROM presentes WHERE precio IS NOT NULL
        )
        SELECT id_comercio, dias, count(*) AS huecos FROM saltos WHERE dias > 0 GROUP BY 1, 2""")


def crear_productos(con: duckdb.DuckDBPyConnection, productos: str, unidades: Path) -> None:
    """Crea la tabla `productos`: una fila por comercio y EAN, con precio y contenido.

    El precio es la media geométrica de las sucursales. El contenido se lleva a
    una unidad común (g, ml, un, m, m2) con el catálogo `dbt/seeds/unidades.csv`.
    """
    con.execute(f"""
        CREATE OR REPLACE TABLE productos AS
        SELECT id_comercio, CAST(id_producto AS BIGINT) AS ean, min(descripcion) AS descripcion,
               exp(avg(ln(precio_lista))) AS precio, count(*) AS filas,
               min(TRY_CAST(cantidad_presentacion AS DOUBLE) * factor) AS contenido,
               min(unidad) AS unidad
        FROM {productos}
        LEFT JOIN read_csv('{unidades.as_posix()}', header = true) AS u
          ON u.unidad_informada = regexp_replace(
                 upper(trim(unidad_medida_presentacion)), '[^A-ZÑ0-9]', '', 'g')
        WHERE {FILTRO} GROUP BY 1, 2""")


def ean_valido(columna: str) -> str:
    """Expresión SQL: ¿el dígito verificador del código de 13 dígitos es correcto?

    Los dígitos en posición par pesan 3 y los demás 1; con el verificador, la
    suma tiene que ser múltiplo de 10. Es la regla de GS1.
    """
    texto = f"lpad(CAST({columna} AS VARCHAR), 13, '0')"
    suma = " + ".join(
        f"{3 if i % 2 == 0 else 1} * CAST(substr({texto}, {i}, 1) AS INTEGER)" for i in range(1, 14)
    )
    return f"(({suma}) % 10 = 0)"


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Arma la historia de precios por sucursal.")
    parser.add_argument("carpeta", type=Path, help="Parquet de src.conversion")
    args = parser.parse_args(argumentos)
    con = conectar(args.carpeta / "temporal")
    armar_historia(con, args.carpeta, args.carpeta / "historia")
    return 0


if __name__ == "__main__":
    sys.exit(main())
