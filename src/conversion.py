"""Convierte los zips diarios de SEPA a Parquet, sin perder filas en silencio.

    python -m src.conversion <carpeta de zips> <carpeta de salida> [fecha ...]

Por cada día escribe tres archivos:
- `productos_AAAA-MM-DD.parquet`: una fila por producto y sucursal.
- `sucursales_AAAA-MM-DD.parquet`: una fila por sucursal.
- `archivos_AAAA-MM-DD.parquet`: una fila por comercio, con el nombre, la fecha
  que figura al pie de su archivo y cuántas líneas no se pudieron leer.

Cada línea se separa a mano por `|` en lugar de dejar que el lector de CSV
adivine: así una comilla suelta en una descripción no se come las filas
siguientes, y lo que no entra en el formato se cuenta en lugar de descartarse.
"""

import argparse
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import duckdb

COLUMNAS_PRODUCTOS = [
    "id_comercio",
    "id_bandera",
    "id_sucursal",
    "id_producto",
    "productos_ean",
    "productos_descripcion",
    "productos_cantidad_presentacion",
    "productos_unidad_medida_presentacion",
    "productos_marca",
    "productos_precio_lista",
    "productos_precio_referencia",
    "productos_cantidad_referencia",
    "productos_unidad_medida_referencia",
    "productos_precio_unitario_promo1",
    "productos_leyenda_promo1",
    "productos_precio_unitario_promo2",
    "productos_leyenda_promo2",
]
COLUMNAS_SUCURSALES = 21
COLUMNAS_COMERCIO = 8
ENTEROS = {"id_comercio", "id_bandera", "id_sucursal"}
DECIMALES = {
    "productos_precio_lista",
    "productos_precio_referencia",
    "productos_precio_unitario_promo1",
    "productos_precio_unitario_promo2",
}
PIE = re.compile(r"[úu]ltima actualizaci[óo]n:\s*(\d{4}-\d{2}-\d{2})", re.IGNORECASE)


def leer_filas(texto: str, columnas: int) -> tuple[list[list[str]], int]:
    """Separa un CSV chico en filas y une las que tienen un salto de línea en el medio.

    Devuelve las filas y cuántas hubo que unir. Falla si sobra o falta una columna.
    """
    filas, unidas = [], 0
    pendiente, partes = "", 0
    for linea in texto.lstrip("\ufeff").splitlines()[1:]:
        linea = linea.replace("\x00", "")
        if not pendiente and (not linea.strip() or PIE.search(linea)):
            continue
        pendiente += linea
        partes += 1
        if pendiente.count("|") < columnas - 1:
            continue
        fila = [valor.strip() for valor in pendiente.split("|")]
        if len(fila) != columnas:
            raise ValueError(f"fila con {len(fila)} columnas en lugar de {columnas}: {pendiente}")
        filas.append(fila)
        unidas += partes > 1
        pendiente, partes = "", 0
    if pendiente and not PIE.search(pendiente):
        raise ValueError(f"fila incompleta al final: {pendiente}")
    return filas, unidas


def fecha_del_pie(texto: str) -> date | None:
    """Fecha de la línea "Última actualización: …" con la que cierra cada archivo."""
    encontrada = PIE.search(texto[-200:])
    return date.fromisoformat(encontrada.group(1)) if encontrada else None


def _sql_productos(carpeta: Path) -> str:
    """Consulta que lee cada `productos.csv` línea por línea y separa las columnas."""
    campos = []
    for i, nombre in enumerate(COLUMNAS_PRODUCTOS, start=1):
        valor = f"nullif(trim(c[{i}]), '')"
        if nombre in ENTEROS:
            valor = f"TRY_CAST({valor} AS INTEGER)"
        elif nombre in DECIMALES:
            valor = f"TRY_CAST({valor} AS DOUBLE)"
        campos.append(f"{valor} AS {nombre.removeprefix('productos_')}")
    return f"""
        SELECT {", ".join(campos)}, len(c) AS columnas, archivo
        FROM (
            SELECT string_split(rtrim(linea, chr(13)), '|') AS c,
                   parse_filename(filename, true) AS archivo
            FROM read_csv('{carpeta.as_posix()}/*.csv', columns={{'linea': 'VARCHAR'}},
                          auto_detect=false, header=false, skip=1, delim='\x01',
                          quote='', escape='', filename=true)
            WHERE linea IS NOT NULL AND trim(linea, chr(13) || chr(0) || ' ') <> ''
              AND NOT regexp_matches(linea, '^.{{0,3}}ltima actualizaci', 'i')
        )"""


def convertir_dia(ruta: Path, salida: Path, memoria: str = "400MB", hilos: int = 2) -> None:
    """Convierte un zip diario a los tres Parquet del día."""
    fecha = date.fromisoformat(ruta.stem.removeprefix("sepa_"))
    salida.mkdir(parents=True, exist_ok=True)
    temporal = Path(tempfile.mkdtemp(prefix=f"{fecha}_", dir=salida))
    try:
        (temporal / "csv").mkdir()
        con = duckdb.connect(
            config={"memory_limit": memoria, "threads": hilos, "temp_directory": str(temporal)}
        )
        con.execute("SET preserve_insertion_order = false; SET enable_progress_bar = false")
        con.execute(
            """CREATE TABLE sucursales (id_comercio INTEGER, id_bandera INTEGER,
               id_sucursal INTEGER, nombre VARCHAR, tipo VARCHAR, latitud DOUBLE, longitud DOUBLE,
               localidad VARCHAR, provincia VARCHAR)"""
        )
        con.execute(
            """CREATE TABLE archivos (archivo VARCHAR, id_comercio INTEGER, id_bandera INTEGER,
               razon_social VARCHAR, bandera VARCHAR, actualizado DATE,
               sucursales_unidas INTEGER)"""
        )
        with zipfile.ZipFile(ruta) as externo:
            for nombre in externo.namelist():
                if nombre.lower().endswith(".zip"):
                    _cargar_comercio(con, externo, nombre, temporal / "csv")

        con.execute(
            f"""COPY ({_sql_productos(temporal / "csv")})
                TO '{(temporal / "todo.parquet").as_posix()}' (FORMAT parquet)"""
        )
        todo = f"read_parquet('{(temporal / 'todo.parquet').as_posix()}')"
        validas = f"columnas = {len(COLUMNAS_PRODUCTOS)} AND id_comercio IS NOT NULL"
        consultas = {
            "productos": f"""SELECT DATE '{fecha}' AS fecha, * EXCLUDE (columnas, archivo)
                             FROM {todo} WHERE {validas}""",
            "sucursales": f"SELECT DATE '{fecha}' AS fecha, * FROM sucursales",
            "archivos": f"""
                SELECT DATE '{fecha}' AS fecha, a.* EXCLUDE (archivo), p.filas, p.filas_ilegibles
                FROM archivos a LEFT JOIN (
                    SELECT archivo, count(*) FILTER ({validas}) AS filas,
                           count(*) FILTER (NOT ({validas})) AS filas_ilegibles
                    FROM {todo} GROUP BY 1) p USING (archivo)""",
        }
        for tabla, consulta in consultas.items():
            parcial = temporal / f"{tabla}.parquet"
            con.execute(
                f"COPY ({consulta}) TO '{parcial.as_posix()}' (FORMAT parquet, COMPRESSION zstd)"
            )
        con.close()
        for tabla in consultas:
            (temporal / f"{tabla}.parquet").replace(salida / f"{tabla}_{fecha}.parquet")
    finally:
        shutil.rmtree(temporal)


def _cargar_comercio(
    con: duckdb.DuckDBPyConnection, externo: zipfile.ZipFile, nombre: str, carpeta: Path
) -> None:
    """Carga comercio y sucursales, y deja `productos.csv` en disco para leerlo después."""
    archivo = Path(nombre).stem
    with externo.open(nombre) as contenido, zipfile.ZipFile(contenido) as interno:
        nombres = {n.lower(): n for n in interno.namelist()}
        textos = {
            n: interno.read(nombres[f"{n}.csv"]).decode("utf-8") for n in ("comercio", "sucursales")
        }
        with (
            interno.open(nombres["productos.csv"]) as origen,
            (carpeta / f"{archivo}.csv").open("wb") as destino,
        ):
            encabezado = origen.readline()
            if encabezado.decode("utf-8-sig").strip().split("|") != COLUMNAS_PRODUCTOS:
                raise ValueError(f"{archivo}: cambiaron las columnas de productos.csv")
            destino.write(encabezado)
            shutil.copyfileobj(origen, destino, 1024 * 1024)

    sucursales, unidas = leer_filas(textos["sucursales"], COLUMNAS_SUCURSALES)
    if sucursales:  # Cencosud mandó la lista vacía el 25/12/2026
        con.executemany(
            """INSERT INTO sucursales VALUES (?, ?, ?, ?, ?, TRY_CAST(? AS DOUBLE),
               TRY_CAST(? AS DOUBLE), ?, nullif(?, ''))""",
            [[*s[0:5], s[7], s[8], s[12], s[13]] for s in sucursales],
        )
    actualizado = fecha_del_pie(textos["comercio"])
    comercios, _ = leer_filas(textos["comercio"], COLUMNAS_COMERCIO)
    con.executemany(
        "INSERT INTO archivos VALUES (?, ?, ?, ?, ?, ?, ?)",
        [[archivo, c[0], c[1], c[3], c[4], actualizado, unidas] for c in comercios],
    )


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convierte zips de SEPA a Parquet.")
    parser.add_argument("zips", type=Path)
    parser.add_argument("salida", type=Path)
    parser.add_argument("fechas", nargs="*", type=date.fromisoformat, help="por defecto, todas")
    args = parser.parse_args(argumentos)
    fechas = {f.isoformat() for f in args.fechas}
    for ruta in sorted(args.zips.glob("sepa_*.zip")):
        if not fechas or ruta.stem.removeprefix("sepa_") in fechas:
            convertir_dia(ruta, args.salida)
            print(f"{ruta.name}: convertido", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
