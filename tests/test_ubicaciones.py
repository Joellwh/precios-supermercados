import pytest

from src.publicacion import conectar
from src.ubicaciones import ubicar_pendientes


def respuesta(coordenadas):
    """Como responde Georef: Quilmes para todo, salvo lo que cae en el mar (longitud > -50)."""
    en_tierra = {
        "provincia": {"id": "06", "nombre": "Buenos Aires"},
        "departamento": {"id": "06658", "nombre": "Quilmes"},
    }
    en_el_mar = {clave: {"id": None, "nombre": None} for clave in en_tierra}
    return {
        "resultados": [
            {"ubicacion": {"lat": lat, "lon": lon, **(en_el_mar if lon > -50 else en_tierra)}}
            for lat, lon in coordenadas
        ]
    }


@pytest.fixture
def nube(tmp_path):
    con = conectar(":memory:", tmp_path)
    yield con
    con.close()


def agregar_sucursal(nube, numero, latitud, longitud):
    nube.execute(
        "INSERT INTO crudo.catalogo_sucursales VALUES (5, 1, ?, 'Centro', 'Super', ?, ?, '', '')",
        [numero, latitud, longitud],
    )


def test_consulta_solo_las_coordenadas_nuevas(nube):
    pedidas = []

    def consultar(coordenadas):
        pedidas.append(coordenadas)
        return respuesta(coordenadas)

    agregar_sucursal(nube, 1, -34.7, -58.2)
    agregar_sucursal(nube, 2, -34.7, -58.2)
    assert ubicar_pendientes(nube, consultar) == (1, 0)
    agregar_sucursal(nube, 3, -34.8, -58.3)
    assert ubicar_pendientes(nube, consultar) == (1, 0)
    assert ubicar_pendientes(nube, consultar) == (0, 0)
    assert pedidas == [[(-34.7, -58.2)], [(-34.8, -58.3)]]


def test_corrige_el_signo_menos_que_falta(nube):
    agregar_sucursal(nube, 1, -34.7, 58.2)
    ubicar_pendientes(nube, respuesta)
    assert nube.execute("FROM crudo.ubicaciones").fetchall() == [
        (-34.7, -58.2, "06", "Buenos Aires", "06658", "Quilmes")
    ]


def test_lo_que_no_se_puede_ubicar_no_se_guarda(nube):
    agregar_sucursal(nube, 1, -34.7, -58.2)
    agregar_sucursal(nube, 2, 0, 0)
    assert ubicar_pendientes(nube, respuesta) == (1, 1)
    assert nube.execute("SELECT count(*) FROM crudo.ubicaciones").fetchone() == (1,)


def test_una_respuesta_incompleta_o_desordenada_se_rechaza(nube):
    agregar_sucursal(nube, 1, -34.7, -58.2)
    agregar_sucursal(nube, 2, -34.8, -58.3)
    with pytest.raises(ValueError, match="se pidieron 2"):
        ubicar_pendientes(nube, lambda c: respuesta(c[:1]))
    with pytest.raises(ValueError, match="otro orden"):
        ubicar_pendientes(nube, lambda c: respuesta(c[::-1]))
    assert nube.execute("SELECT count(*) FROM crudo.ubicaciones").fetchone() == (0,)
