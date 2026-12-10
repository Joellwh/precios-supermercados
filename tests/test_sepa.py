from datetime import date

import pytest

from src.sepa import Recurso, esta_atrasado, fecha_del_zip, recursos_zip


def test_recursos_zip_descarta_lo_que_no_es_un_zip():
    respuesta = {
        "result": {
            "resources": [
                {
                    "name": "Lunes",
                    "format": "ZIP",
                    "url": "https://x/lunes.zip",
                    "size": 320_000_000,
                },
                {"name": "Metadata", "format": "PDF", "url": "https://x/m.pdf", "size": None},
            ]
        }
    }
    assert recursos_zip(respuesta) == [Recurso("Lunes", "https://x/lunes.zip", 320.0)]


def test_fecha_del_zip_lee_la_primera_carpeta():
    # Con la forma del principio del zip del miércoles 2026-12-09.
    principio = (
        b"PK\x03\x04\n\x00\x00\x00\x00\x00" + b"\x00" * 20 + b"2026-12-09/UT\t\x00"
        b"PK\x03\x04" + b"\x00" * 26 + b"2026-12-09/sepa_2_comercio-sepa-10_2026-12-08_01-05-08.zip"
    )
    assert fecha_del_zip(principio) == date(2026, 12, 9)


@pytest.mark.parametrize(
    "principio",
    [
        b"",
        b"<html>2026-12-09/ acceso denegado</html>",  # página de bloqueo con una fecha
        b"PK\x03\x04 sin carpeta",
    ],
)
def test_fecha_del_zip_rechaza_lo_que_no_es_sepa(principio):
    with pytest.raises(ValueError):
        fecha_del_zip(principio)


@pytest.mark.parametrize(("dia", "atrasado"), [(9, False), (7, False), (6, True)])
def test_esta_atrasado_tolera_dos_dias(dia, atrasado):
    assert esta_atrasado(date(2026, 12, dia), hoy=date(2026, 12, 9)) is atrasado
