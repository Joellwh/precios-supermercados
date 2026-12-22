from datetime import date
from pathlib import Path

import duckdb
import pytest

from src.perfilado import (
    armar_historia,
    comercios_congelados,
    conectar,
    crear_cambios,
    crear_huecos,
    crear_productos,
    crear_resumen_diario,
    ean_valido,
    fechas_disponibles,
)

UNIDADES = Path(__file__).parent.parent / "dbt" / "seeds" / "unidades.csv"
YERBA, ARROZ = 7790387000016, 7790070318077


@pytest.fixture
def con(tmp_path):
    conexion = conectar(tmp_path / "temporal", memoria="200MB", hilos=1)
    yield conexion
    conexion.close()


def crear_historia(con, *filas):
    """Cada fila: (comercio, ean, [precio de cada día])."""
    con.execute(
        "CREATE TABLE h (id_comercio INT, id_bandera INT, id_sucursal INT, ean BIGINT, "
        "precios DOUBLE[])"
    )
    con.executemany("INSERT INTO h VALUES (?, 1, 1, ?, ?)", [list(f) for f in filas])


def test_armar_historia_alinea_los_dias_y_filtra(con, tmp_path):
    productos = {
        date(2026, 12, 2): [(10, "0001", "1", 100.0), (10, "0001", "1", 90.0), (24, "1", "1", 5.0)],
        date(2026, 12, 3): [(10, "0001", "1", 0.0), (10, "0002", "0", 50.0), (12, "7", "1", 8.0)],
        date(2026, 12, 4): [(10, "0001", "1", 110.0)],
    }
    for fecha, filas in productos.items():
        valores = ", ".join(
            f"(DATE '{fecha}', {c}, 1, 1, '{p}', '{e}', {x})" for c, p, e, x in filas
        )
        con.execute(f"""COPY (SELECT * FROM (VALUES {valores}) t(fecha, id_comercio, id_bandera,
            id_sucursal, id_producto, ean, precio_lista))
            TO '{(tmp_path / f"productos_{fecha}.parquet").as_posix()}' (FORMAT parquet)""")

    assert fechas_disponibles(tmp_path) == list(productos)
    armar_historia(con, tmp_path, tmp_path / "historia")
    archivos = (tmp_path / "historia").as_posix()
    # Repetido: el más bajo. Precio cero: sin dato. Sin EAN y farmacia: afuera.
    assert con.execute(
        f"SELECT id_comercio, ean, precios FROM '{archivos}/*.parquet' ORDER BY 1"
    ).fetchall() == [(10, 1, [90.0, None, 110.0]), (12, 7, [None, 8.0, None])]


def test_cambios_compara_con_el_ultimo_precio_conocido(con):
    crear_historia(
        con,
        (10, YERBA, [100.0, None, 110.0, 110.0]),  # cambia después de un hueco
        (10, ARROZ, [50.0, 40.0, 40.0, 50.0]),  # baja y vuelve
        (12, YERBA, [80.0, None, 80.0, 80.0]),  # falta un día, pero no cambia
    )
    crear_cambios(con, "h")
    assert con.execute(
        "SELECT ean, dia, dia_anterior, anterior, precio, volvio FROM cambios ORDER BY ean, dia"
    ).fetchall() == [
        (ARROZ, 2, 1, 50.0, 40.0, True),
        (ARROZ, 4, 3, 40.0, 50.0, False),
        (YERBA, 3, 1, 100.0, 110.0, False),
    ]


def test_resumen_diario_no_cuenta_al_comercio_que_falto(con):
    crear_historia(
        con,
        (10, YERBA, [100.0, 110.0, 105.0]),
        (10, ARROZ, [50.0, None, 50.0]),
        (12, YERBA, [80.0, None, 80.0]),  # el comercio 12 no informó el día 2
    )
    crear_resumen_diario(con, "h", 3)
    assert con.execute("SELECT * FROM resumen ORDER BY ALL").fetchall() == [
        (10, 2, 1, 1, 0, 0, 1),
        (10, 3, 1, 0, 1, 1, 0),
    ]


@pytest.mark.parametrize(
    ("codigo", "valido"),
    [(7790895000997, True), (7790895000998, False), (77903518, True), (4006381333931, True)],
)
def test_ean_valido(codigo, valido):
    assert duckdb.execute(f"SELECT {ean_valido(codigo)}").fetchone() == (valido,)


def test_comercios_congelados(con):
    con.execute("""CREATE TABLE a AS SELECT * FROM (VALUES
        (47, DATE '2026-12-09', DATE '2025-06-11'),
        (10, DATE '2026-12-09', DATE '2026-12-02'),
        (20, DATE '2026-12-09', DATE '2026-12-08')) t(id_comercio, fecha, actualizado)""")
    assert comercios_congelados(con, "a") == [47]


def test_huecos_cuenta_solo_los_que_vuelven(con):
    crear_historia(
        con,
        (10, YERBA, [1.0, None, 1.0, None, None, 1.0]),
        (10, ARROZ, [None, 1.0, None, 1.0, 1.0, None]),  # ni el principio ni el final son huecos
        (12, YERBA, [1.0, 1.0, 1.0, 1.0, 1.0, 1.0]),
    )
    crear_huecos(con, "h")
    assert con.execute("SELECT * FROM huecos ORDER BY ALL").fetchall() == [(10, 1, 2), (10, 2, 1)]


def test_productos_promedia_sucursales_y_unifica_el_contenido(con):
    con.execute("""CREATE TABLE p AS SELECT * FROM (VALUES
        (10, '0007790387000016', '1', 'YERBA 1KG', 100.0, '1', 'Kg.'),
        (10, '0007790387000016', '1', 'YERBA 1KG', 400.0, '1', 'Kg.'),
        (12, '7790387000016', '1', 'YERBA X 1000 GR', 210.0, '1000', 'grm'),
        (12, '7790070318077', '1', 'ARROZ', 50.0, '1', 'zzz')) t(id_comercio, id_producto, ean,
        descripcion, precio_lista, cantidad_presentacion, unidad_medida_presentacion)""")
    crear_productos(con, "p", UNIDADES)
    assert con.execute(
        "SELECT id_comercio, ean, round(precio, 6), filas, contenido, unidad FROM productos "
        "ORDER BY ALL"
    ).fetchall() == [
        (10, YERBA, 200.0, 2, 1000.0, "g"),
        (12, ARROZ, 50.0, 1, None, None),
        (12, YERBA, 210.0, 1, 1000.0, "g"),
    ]
