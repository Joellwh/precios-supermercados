import io
import json
import zipfile
from datetime import date

import pytest

from src import descarga
from src.descarga import bajar_y_controlar, controlar_zip, leer_guardadas

FECHA = date(2026, 12, 14)


def zip_de_sepa(carpeta: str = "2026-12-14", comercios: int = 2) -> bytes:
    """Un zip con la forma del de SEPA: una carpeta con la fecha y un zip por comercio."""
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as z:
        for i in range(comercios):
            z.writestr(f"{carpeta}/sepa_comercio-{i}.zip", b"precios")
    return contenido.getvalue()


class Respuesta(io.BytesIO):
    """Imita la respuesta de urllib: datos más el tamaño anunciado."""

    def __init__(self, datos: bytes, anunciado: int | None = None):
        super().__init__(datos)
        self.headers = {"Content-Length": str(len(datos) if anunciado is None else anunciado)}


def portal(*respuestas):
    """Un `abrir` falso que devuelve una respuesta (o lanza un error) por llamada."""
    pendientes = list(respuestas)

    def abrir(url, timeout):
        siguiente = pendientes.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente

    return abrir


def test_leer_guardadas_ignora_las_lineas_vacias():
    assert leer_guardadas("2026-12-14\n\n2026-12-15\n") == {FECHA, date(2026, 12, 15)}


def test_controlar_zip_cuenta_los_comercios(tmp_path):
    ruta = tmp_path / "z.zip"
    ruta.write_bytes(zip_de_sepa(comercios=3))
    assert controlar_zip(ruta, FECHA) == 3


def test_controlar_zip_rechaza_otra_fecha(tmp_path):
    ruta = tmp_path / "z.zip"
    ruta.write_bytes(zip_de_sepa(carpeta="2026-12-07"))
    with pytest.raises(ValueError, match="2026-12-14"):
        controlar_zip(ruta, FECHA)


def test_controlar_zip_rechaza_un_zip_dañado(tmp_path):
    datos = bytearray(zip_de_sepa())
    datos[datos.index(b"precios")] ^= 0xFF  # altera un byte del contenido: falla el CRC
    ruta = tmp_path / "z.zip"
    ruta.write_bytes(bytes(datos))
    with pytest.raises(ValueError, match="dañado"):
        controlar_zip(ruta, FECHA)


def test_reintenta_hasta_que_llega_sano(tmp_path):
    bueno = zip_de_sepa()
    abrir = portal(
        OSError("conexión cortada"),
        Respuesta(bueno[:-10], anunciado=len(bueno)),  # llegó incompleto
        Respuesta(bueno),
    )
    ruta = bajar_y_controlar("https://x", FECHA, tmp_path, abrir=abrir, pausa=0)
    assert ruta.name == "sepa_2026-12-14.zip"
    assert ruta.read_bytes() == bueno
    assert [p.name for p in tmp_path.iterdir()] == ["sepa_2026-12-14.zip"]


def test_no_guarda_nada_si_fallan_todos_los_intentos(tmp_path):
    abrir = portal(*[Respuesta(b"<html>error</html>")] * 2)
    with pytest.raises(OSError, match="2026-12-14"):
        bajar_y_controlar("https://x", FECHA, tmp_path, abrir=abrir, intentos=2, pausa=0)
    assert list(tmp_path.iterdir()) == []


@pytest.fixture
def portal_sin_bajadas(tmp_path, monkeypatch):
    """Ejecuta `main` con un portal que ofrece un zip ya guardado y responde lo que se le pase."""
    dataset = {"result": {"resources": [{"name": "Lunes", "url": "u", "size": 1, "format": "ZIP"}]}}
    (tmp_path / "sepa_2026-12-14.zip").touch()
    monkeypatch.setattr(descarga.time, "sleep", lambda segundos: None)

    def ejecutar(*respuestas):
        pendientes = list(respuestas)

        def leer(url, cantidad=None):
            siguiente = pendientes.pop(0)
            if isinstance(siguiente, Exception):
                raise siguiente
            return siguiente

        monkeypatch.setattr(descarga, "leer", leer)
        return descarga.main([str(tmp_path)]), len(pendientes)

    return ejecutar, json.dumps(dataset).encode()


def test_reintenta_las_consultas_previas(portal_sin_bajadas):
    ejecutar, dataset = portal_sin_bajadas
    codigo, sin_usar = ejecutar(
        OSError("sin respuesta"),
        b"<html>mantenimiento</html>",
        dataset,
        OSError("sin respuesta"),
        zip_de_sepa(),
    )
    assert (codigo, sin_usar) == (0, 0)


def test_avisa_si_el_portal_no_responde_nunca(portal_sin_bajadas, capsys):
    ejecutar, _ = portal_sin_bajadas
    codigo, sin_usar = ejecutar(*[OSError("sin respuesta")] * descarga.INTENTOS)
    assert (codigo, sin_usar) == (1, 0)
    assert "ERROR: no se pudo consultar el portal" in capsys.readouterr().out
