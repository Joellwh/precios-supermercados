import json
from datetime import date

import duckdb
import pytest

from src.dolar import leer_dolar, main

LUNES, MARTES = ("2026-12-14", 1629.4), ("2026-12-15", 1628.0)


def respuesta(*cotizaciones, total=None, variable=5):
    """Una respuesta como la de la API del BCRA."""
    detalle = [{"fecha": f, "valor": v} for f, v in cotizaciones]
    cantidad = len(detalle) if total is None else total
    return json.dumps(
        {
            "metadata": {"resultset": {"count": cantidad}},
            "results": [{"idVariable": variable, "detalle": detalle}],
        }
    ).encode()


def cargar(carpeta, contenido):
    archivo = carpeta / "dolar.json"
    archivo.write_bytes(contenido)
    return main([str(archivo), "--datos", str(carpeta)])


def guardado(carpeta):
    with duckdb.connect(carpeta / "precios.duckdb", read_only=True) as con:
        return con.execute("FROM crudo.dolar ORDER BY fecha").fetchall()


@pytest.mark.parametrize(
    ("contenido", "motivo"),
    [
        (b"<html>Acceso denegado</html>", "no es la respuesta"),
        (respuesta(LUNES, variable=4), "no es la respuesta"),
        (respuesta(LUNES, total=2), "1 cotizaciones de 2"),
        (respuesta(), "0 cotizaciones de 0"),
    ],
)
def test_leer_dolar_rechaza_un_archivo_que_no_sirve(contenido, motivo):
    with pytest.raises(ValueError, match=motivo):
        leer_dolar(contenido)


def test_cargar_reemplaza_y_toma_las_correcciones(tmp_path):
    assert cargar(tmp_path, respuesta((LUNES[0], 1600.0))) == 0
    assert cargar(tmp_path, respuesta(MARTES, LUNES)) == 0
    assert guardado(tmp_path) == [(date(2026, 12, 14), 1629.4), (date(2026, 12, 15), 1628.0)]


@pytest.mark.parametrize(
    "contenido",
    [
        respuesta(LUNES),
        respuesta(LUNES, ("2026-12-11", 1629.1)),
        respuesta(LUNES, LUNES, MARTES),
        respuesta(LUNES, (MARTES[0], 0)),
    ],
    ids=["más corta", "más vieja", "día repetido", "valor en cero"],
)
def test_una_carga_que_falla_deja_la_serie_anterior(tmp_path, contenido):
    cargar(tmp_path, respuesta(MARTES, LUNES))
    antes = guardado(tmp_path)
    assert cargar(tmp_path, contenido) == 1
    assert guardado(tmp_path) == antes


def test_un_archivo_que_no_existe_da_error(tmp_path):
    assert main([str(tmp_path / "no-esta.json"), "--datos", str(tmp_path)]) == 1
