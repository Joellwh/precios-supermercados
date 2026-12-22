from datetime import date

import pytest

from src.carga import abrir_base
from src.ipc import CATEGORIAS, COLUMNAS_IPC, REGIONES, cargar_ipc, crear_tablas, leer_ipc

OCTUBRE = ("01.1.1", "Pan y cereales", date(2026, 10, 1), "GBA", 12881.6)
NOVIEMBRE = ("01.1.1", "Pan y cereales", date(2026, 11, 1), "GBA", 13074.9)


@pytest.fixture
def base(tmp_path):
    con = abrir_base(tmp_path)
    crear_tablas(con)
    yield con
    con.close()


def csv_ipc(*extra, sin=None):
    """Un CSV como el del INDEC, con todas las categorías y regiones de un mes."""
    filas = [
        f"{c};Café, té y azúcar;Clase;202611;12766,4043;1,9;37,7;{r}"
        for c in sorted(CATEGORIAS)
        for r in sorted(REGIONES)
        if (c, r) != sin
    ]
    return "\r\n".join([";".join(COLUMNAS_IPC), *filas, *extra]).encode("latin-1")


def test_leer_ipc_convierte_fecha_coma_decimal_y_tildes():
    filas = leer_ipc(csv_ipc("04.3;Vivienda;Grupos;201612;NA;NA;NA;GBA"))
    assert len(filas) == 9 * 6 + 1
    assert filas[0] == ("01.1.1", "Café, té y azúcar", date(2026, 11, 1), "Cuyo", 12766.4043)
    assert filas[-1] == ("04.3", "Vivienda", date(2016, 12, 1), "GBA", None)


def test_leer_ipc_falla_si_falta_una_categoria_o_cambian_las_columnas():
    with pytest.raises(ValueError, match="02.1.*Cuyo"):
        leer_ipc(csv_ipc(sin=("02.1", "Cuyo")))
    with pytest.raises(ValueError, match="cambiaron las columnas"):
        leer_ipc(b"Codigo;Otra\r\n01;x")


def test_cargar_reemplaza_y_toma_las_correcciones(base):
    provisorio = (*OCTUBRE[:4], 12000.0)
    assert cargar_ipc(base, lambda: [provisorio]) is None
    assert cargar_ipc(base, lambda: [OCTUBRE, NOVIEMBRE]) is None
    assert base.execute("FROM crudo.ipc ORDER BY periodo").fetchall() == [OCTUBRE, NOVIEMBRE]


def sin_conexion():
    raise OSError("sin conexión")


@pytest.mark.parametrize(
    ("bajar", "motivo"),
    [
        (lambda: [OCTUBRE], "más corta o más vieja"),
        (lambda: [OCTUBRE, OCTUBRE, NOVIEMBRE], "ConstraintException"),
        (sin_conexion, "sin conexión"),
    ],
)
def test_una_carga_que_falla_deja_la_serie_anterior(base, bajar, motivo):
    cargar_ipc(base, lambda: [OCTUBRE, NOVIEMBRE])
    assert motivo in cargar_ipc(base, bajar)
    assert base.execute("FROM crudo.ipc ORDER BY periodo").fetchall() == [OCTUBRE, NOVIEMBRE]
    assert base.execute(
        "SELECT resultado, filas, ultimo_mes FROM crudo.cargas_ipc ORDER BY inicio"
    ).fetchall() == [("ok", 2, date(2026, 11, 1)), ("error", None, None)]
