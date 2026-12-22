import json
from datetime import date

import pytest

from src import carga
from src.carga import abrir_base, cargar_dia, crear_vistas, zips_en_releases

DIA_2, DIA_3 = date(2026, 12, 2), date(2026, 12, 3)
YERBA = "5|1|9|0780|1|Yerba|1|KG|Sol|{}|4000|1|KG||||"
ARROZ = "5|1|9|0781|1|Arroz|1|KG|Sol|2000|2000|1|KG||||"


@pytest.fixture
def base(tmp_path):
    con = abrir_base(tmp_path)
    yield con
    con.close()


def precios(con):
    return con.execute(
        "SELECT fecha, descripcion, precio_lista FROM crudo.productos ORDER BY ALL"
    ).fetchall()


def test_zips_en_releases_ignora_los_otros_adjuntos():
    respuesta = [
        {"assets": [{"name": "sepa_2026-12-02.zip", "browser_download_url": "https://a/2"}]},
        {"assets": [{"name": "notas.txt", "browser_download_url": "https://a/n"}]},
        {"assets": []},
    ]
    assert zips_en_releases(respuesta) == {DIA_2: "https://a/2"}


def test_repetir_un_dia_lo_reemplaza_y_no_toca_los_demas(tmp_path, base, crear_zip):
    crudo = tmp_path / "crudo"
    dia_2 = crear_zip(tmp_path / "sepa_2026-12-02.zip", [YERBA.format(4000), ARROZ])
    dia_3 = crear_zip(tmp_path / "sepa_2026-12-03.zip", [YERBA.format(4100)])
    assert cargar_dia(base, DIA_2, lambda _: dia_2, crudo) is None
    assert cargar_dia(base, DIA_3, lambda _: dia_3, crudo) is None
    crear_zip(dia_2, [YERBA.format(3900)])  # el mismo día, corregido y con un producto menos
    assert cargar_dia(base, DIA_2, lambda _: dia_2, crudo) is None

    crear_vistas(base, crudo)
    assert precios(base) == [(DIA_2, "Yerba", 3900.0), (DIA_3, "Yerba", 4100.0)]
    assert base.execute(
        "SELECT fecha, resultado, comercios, filas, filas_ilegibles FROM crudo.cargas "
        "ORDER BY inicio"
    ).fetchall() == [(DIA_2, "ok", 1, 2, 0), (DIA_3, "ok", 1, 1, 0), (DIA_2, "ok", 1, 1, 0)]


def test_una_carga_que_falla_no_toca_lo_que_habia(tmp_path, base, crear_zip):
    crudo = tmp_path / "crudo"
    zip_del_dia = crear_zip(tmp_path / "sepa_2026-12-02.zip", [YERBA.format(4000)])
    cargar_dia(base, DIA_2, lambda _: zip_del_dia, crudo)

    crear_zip(zip_del_dia, [])
    assert "ningún producto" in cargar_dia(base, DIA_2, lambda _: zip_del_dia, crudo)
    zip_del_dia.write_bytes(b"cortado")
    assert "BadZipFile" in cargar_dia(base, DIA_2, lambda _: zip_del_dia, crudo)

    crear_vistas(base, crudo)
    assert precios(base) == [(DIA_2, "Yerba", 4000.0)]
    assert len(list(crudo.iterdir())) == 3  # no quedan temporales
    assert base.execute(
        "SELECT resultado, count(detalle) FROM crudo.cargas GROUP BY 1 ORDER BY 1"
    ).fetchall() == [("error", 2), ("ok", 0)]


def test_main_carga_solo_lo_que_falta(tmp_path, crear_zip, monkeypatch, capsys):
    monkeypatch.setattr(carga, "leer", lambda url: json.dumps([]).encode())
    (tmp_path / "raw").mkdir()
    crear_zip(tmp_path / "raw" / "sepa_2026-12-02.zip", [YERBA.format(4000)])
    assert carga.main(["--datos", str(tmp_path)]) == 0
    crear_zip(tmp_path / "raw" / "sepa_2026-12-03.zip", [YERBA.format(4100)])
    assert carga.main(["--datos", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "2026-12-02: cargado\n2026-12-03: cargado\n"

    assert carga.main(["2026-12-10", "--datos", str(tmp_path)]) == 1
    assert "no está en las releases" in capsys.readouterr().out
