from datetime import timedelta

import duckdb
import pytest

from src import publicacion
from src.publicacion import conectar, copiar_series, main, publicar_dia

INICIO = publicacion.PRIMER_DIA


def dia(numero):
    return INICIO + timedelta(days=numero)


@pytest.fixture
def nube(tmp_path):
    con = conectar(":memory:", tmp_path / "temporal")
    yield con
    con.close()


@pytest.fixture
def publicar(nube, tmp_path):
    """Función que publica un día con {(comercio, ean): precio de lista o (lista, promo)}."""

    def publicar(numero, precios, atraso=0, descripcion="Yerba"):
        fecha = dia(numero)
        filas = []
        for (comercio, ean), precio in precios.items():
            lista, promo = precio if isinstance(precio, tuple) else (precio, None)
            filas.append((fecha, comercio, 1, 9, str(ean), "1", descripcion, lista, promo))
        comercios = sorted({comercio for comercio, _ in precios})
        with duckdb.connect() as con:
            con.execute("""CREATE TABLE productos (fecha DATE, id_comercio INTEGER,
                id_bandera INTEGER, id_sucursal INTEGER, id_producto VARCHAR, ean VARCHAR,
                descripcion VARCHAR, precio_lista DOUBLE, precio_unitario_promo1 DOUBLE,
                marca VARCHAR, cantidad_presentacion VARCHAR,
                unidad_medida_presentacion VARCHAR)""")
            con.execute("""CREATE TABLE sucursales (fecha DATE, id_comercio INTEGER,
                id_bandera INTEGER, id_sucursal INTEGER, nombre VARCHAR, tipo VARCHAR,
                latitud DOUBLE, longitud DOUBLE, localidad VARCHAR, provincia VARCHAR)""")
            con.execute("""CREATE TABLE archivos (fecha DATE, id_comercio INTEGER,
                id_bandera INTEGER, razon_social VARCHAR, bandera VARCHAR, actualizado DATE,
                sucursales_unidas INTEGER, filas BIGINT, filas_ilegibles BIGINT)""")
            con.executemany(
                "INSERT INTO productos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'M', '1', 'KG')", filas
            )
            for comercio in comercios:
                con.execute(
                    "INSERT INTO sucursales VALUES (?, ?, 1, 9, 'Centro', 'Super', 0, 0, '', '')",
                    [fecha, comercio],
                )
                con.execute(
                    "INSERT INTO archivos VALUES (?, ?, 1, 'Sol SA', 'El Sol', ?, 0, 1, 0)",
                    [fecha, comercio, fecha - timedelta(days=atraso)],
                )
            for tabla in ("productos", "sucursales", "archivos"):
                con.execute(f"COPY {tabla} TO '{(tmp_path / tabla).as_posix()}_{fecha}.parquet'")
        return publicar_dia(nube, tmp_path, fecha)

    return publicar


def vigencias(nube, ean=1):
    """Las vigencias de un producto, con los días como números."""

    def numero(fecha):
        return None if fecha is None else (fecha - INICIO).days

    return [
        (lista, promo, numero(desde), numero(hasta), [numero(d) for d in sin_dato])
        for lista, promo, desde, hasta, sin_dato in nube.execute(
            """SELECT precio_lista, precio_promo, desde, hasta, sin_dato
               FROM crudo.vigencias WHERE ean = ? ORDER BY desde""",
            [ean],
        ).fetchall()
    ]


def test_un_precio_que_no_cambia_es_una_sola_fila(nube, publicar):
    assert publicar(0, {(5, 1): 100}) == (1, 0, 0)
    assert publicar(1, {(5, 1): 100}) == (0, 0, 0)
    assert vigencias(nube) == [(100, None, 0, None, [])]


def test_un_cambio_de_precio_o_de_promo_abre_otra_vigencia(nube, publicar):
    publicar(0, {(5, 1): 100})
    publicar(1, {(5, 1): 110})
    publicar(2, {(5, 1): (110, 90)})
    publicar(3, {(5, 1): 100})
    assert vigencias(nube) == [
        (100, None, 0, 0, []),
        (110, None, 1, 1, []),
        (110, 90, 2, 2, []),
        (100, None, 3, None, []),
    ]


def test_una_promo_que_no_baja_el_precio_se_ignora(nube, publicar):
    publicar(0, {(5, 1): (100, 100), (5, 2): (100, 0)})
    assert vigencias(nube, 1) == vigencias(nube, 2) == [(100, None, 0, None, [])]


def test_una_ausencia_corta_sigue_la_vigencia_y_guarda_los_dias_sin_dato(nube, publicar):
    publicar(0, {(5, 1): 100, (5, 2): 50})
    assert publicar(1, {(5, 2): 50}) == (0, 0, 1)
    assert vigencias(nube) == [(100, None, 0, 0, [])]
    publicar(2, {(5, 2): 50})
    assert publicar(3, {(5, 1): 100, (5, 2): 50}) == (0, 1, 0)
    publicar(4, {(5, 2): 50})
    publicar(5, {(5, 1): 100, (5, 2): 50})
    assert vigencias(nube) == [(100, None, 0, None, [1, 2, 4])]


@pytest.mark.parametrize(
    ("faltas", "esperadas"),
    [
        (6, [(100, None, 0, None, [1, 2, 3, 4, 5, 6])]),
        (7, [(100, None, 0, 0, []), (100, None, 8, None, [])]),
    ],
)
def test_a_los_7_dias_de_ausencia_la_vigencia_queda_cerrada(nube, publicar, faltas, esperadas):
    publicar(0, {(5, 1): 100, (5, 2): 50})
    for numero in range(1, faltas + 1):
        publicar(numero, {(5, 2): 50})
    publicar(faltas + 1, {(5, 1): 100, (5, 2): 50})
    assert vigencias(nube) == esperadas


def test_si_el_comercio_no_informa_no_se_cierra_nada(nube, publicar):
    publicar(0, {(5, 1): 100, (6, 2): 50})
    for numero in range(1, 10):
        assert publicar(numero, {(6, 2): 50}) == (0, 0, 0)
    assert publicar(10, {(5, 1): 100, (6, 2): 50}) == (0, 0, 0)
    publicar(11, {(5, 1): 120, (6, 2): 50})
    assert vigencias(nube) == [(100, None, 0, 10, []), (120, None, 11, None, [])]


def test_un_archivo_congelado_cuenta_como_que_no_informo(nube, publicar):
    publicar(0, {(5, 1): 100})
    with pytest.raises(ValueError, match="0 vigencias abiertas"):
        publicar(1, {(5, 1): 120}, atraso=8)
    assert vigencias(nube) == [(100, None, 0, None, [])]


def test_volver_a_un_precio_anterior_no_reabre_la_vigencia_vieja(nube, publicar):
    publicar(0, {(5, 1): 100, (5, 2): 50})
    publicar(1, {(5, 1): 110, (5, 2): 50})
    publicar(2, {(5, 2): 50})
    publicar(3, {(5, 1): 100, (5, 2): 50})
    assert vigencias(nube) == [
        (100, None, 0, 0, []),
        (110, None, 1, 1, []),
        (100, None, 3, None, []),
    ]


def test_un_dia_ya_publicado_o_anterior_se_rechaza(nube, publicar):
    publicar(0, {(5, 1): 100})
    publicar(2, {(5, 1): 100})
    for numero in (1, 2):
        with pytest.raises(ValueError, match="van en orden"):
            publicar(numero, {(5, 1): 999})
    assert vigencias(nube) == [(100, None, 0, None, [])]


def test_con_la_nube_vacia_solo_se_empieza_por_el_primer_dia(publicar):
    with pytest.raises(ValueError, match="hay que empezar por el 2026-12-02"):
        publicar(13, {(5, 1): 100})


def test_sin_token_no_se_conecta_a_motherduck(tmp_path, monkeypatch):
    monkeypatch.delenv("MOTHERDUCK_TOKEN", raising=False)
    with pytest.raises(ValueError, match="falta el token"):
        conectar("md:precios_supermercados", tmp_path)


def test_el_catalogo_guarda_la_ultima_descripcion(nube, publicar):
    publicar(0, {(5, 1): 100, (5, 2): 50})
    publicar(1, {(5, 1): 100}, descripcion="Yerba 1 kg")
    assert nube.execute(
        "SELECT ean, descripcion FROM crudo.catalogo_productos ORDER BY ean"
    ).fetchall() == [(1, "Yerba 1 kg"), (2, "Yerba")]
    assert nube.execute("SELECT count(*) FROM crudo.catalogo_sucursales").fetchone() == (1,)


def test_copiar_series_reemplaza_y_rechaza_una_mas_corta(nube, tmp_path):
    base = tmp_path / "precios.duckdb"

    def guardar(filas):
        with duckdb.connect(base) as con:
            con.execute("CREATE SCHEMA IF NOT EXISTS crudo")
            con.execute(f"CREATE OR REPLACE TABLE crudo.dolar AS FROM range({filas}) AS t(valor)")

    guardar(2)
    assert copiar_series(nube, base) == ["dolar"]
    guardar(3)
    copiar_series(nube, base)
    guardar(1)
    with pytest.raises(ValueError, match="dolar tiene 1 filas"):
        copiar_series(nube, base)
    assert nube.execute("SELECT count(*) FROM crudo.dolar").fetchone() == (3,)


@pytest.fixture
def correr_main(tmp_path, monkeypatch, crear_zip):
    """Función que corre `main` con los días dados (del 2 en adelante) como disponibles."""
    raw = tmp_path / "raw"
    raw.mkdir()

    def correr(numeros, *opciones):
        fechas = {dia(numero) for numero in numeros}
        for fecha in fechas:
            crear_zip(
                raw / f"sepa_{fecha}.zip",
                ["5|1|9|7790001000019|1|Yerba|1|KG|Marca|100|100|1|KG||||"],
            )
        monkeypatch.setattr(
            publicacion, "fuente_de_zips", lambda _: (fechas, lambda f: raw / f"sepa_{f}.zip")
        )
        destino = tmp_path / "nube.duckdb"
        codigo = main(["--datos", str(tmp_path), "--destino", str(destino), *opciones])
        with duckdb.connect(destino) as con:
            filas = con.execute("SELECT fecha FROM crudo.publicaciones ORDER BY 1").fetchall()
        return codigo, [(fecha - INICIO).days for (fecha,) in filas]

    return correr


def test_main_carga_y_publica_solo_los_dias_que_faltan(correr_main, capsys):
    assert correr_main([0, 1]) == (0, [0, 1])
    assert "2026-12-02: 1 nuevas" in capsys.readouterr().out
    assert correr_main([0, 1]) == (0, [0, 1])
    assert "nuevas" not in capsys.readouterr().out


def test_main_se_frena_en_el_primer_dia_que_falta_y_sigue_cuando_aparece(correr_main, capsys):
    assert correr_main([0, 1, 3]) == (1, [0, 1])
    assert "falta el 2026-12-04" in capsys.readouterr().out
    assert correr_main([0, 1, 2, 3]) == (0, [0, 1, 2, 3])


def test_main_saltea_solo_los_dias_pedidos(correr_main, capsys):
    assert correr_main([0, 2, 4], "--saltear", "2026-12-03") == (1, [0, 2])
    assert "falta el 2026-12-05" in capsys.readouterr().out


def test_main_no_saltea_un_dia_que_esta_disponible(correr_main):
    assert correr_main([0, 1, 2], "--saltear", "2026-12-03") == (0, [0, 1, 2])
