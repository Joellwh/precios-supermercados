"""Estado del dataset SEPA (Precios Claros) en el portal de datos abiertos.

El portal ofrece un zip por día de la semana y cada uno se pisa a los siete días.
Este módulo dice qué fecha tiene adentro cada zip sin bajarlo entero:

    python -m src.sepa

Termina con error si no se puede leer algún zip o si el más nuevo está atrasado.
"""

import json
import re
import sys
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

URL_DATASET = "https://datos.produccion.gob.ar/api/3/action/package_show?id=sepa-precios"
HORA_ARGENTINA = timezone(timedelta(hours=-3))
ESPERA_SEGUNDOS = 60
ATRASO_MAXIMO_DIAS = 2

# La primera entrada del zip es una carpeta con la fecha: "2026-12-09/". Su
# nombre está en los primeros bytes. El portal ignora los pedidos de una parte
# del archivo (HTTP Range), así que se lee el principio y se corta la conexión.
BYTES_DEL_PRINCIPIO = 1024
CARPETA_CON_FECHA = re.compile(rb"(\d{4}-\d{2}-\d{2})/")


@dataclass(frozen=True)
class Recurso:
    nombre: str
    url: str
    megabytes: float


def recursos_zip(respuesta: dict) -> list[Recurso]:
    """Los zips diarios que figuran en la respuesta de la API del portal."""
    return [
        Recurso(r["name"], r["url"], r["size"] / 1e6)
        for r in respuesta["result"]["resources"]
        if r["format"] == "ZIP"
    ]


def fecha_del_zip(principio: bytes) -> date:
    """La fecha de los precios, leída del principio del zip."""
    encontrada = CARPETA_CON_FECHA.search(principio)
    if not principio.startswith(b"PK") or encontrada is None:
        raise ValueError("el archivo no es un zip de SEPA con la fecha en la primera carpeta")
    return date.fromisoformat(encontrada.group(1).decode())


def esta_atrasado(mas_nueva: date, hoy: date) -> bool:
    return (hoy - mas_nueva).days > ATRASO_MAXIMO_DIAS


def _leer(url: str, cantidad: int | None = None) -> bytes:
    with urllib.request.urlopen(url, timeout=ESPERA_SEGUNDOS) as respuesta:
        return respuesta.read(cantidad)


def main() -> int:
    try:
        recursos = recursos_zip(json.loads(_leer(URL_DATASET)))
    except OSError as error:
        print(f"ERROR: no se pudo consultar el portal: {error}")
        return 1

    fechas = []
    for recurso in recursos:
        try:
            fecha = fecha_del_zip(_leer(recurso.url, BYTES_DEL_PRINCIPIO))
        except (OSError, ValueError) as error:
            print(f"{recurso.nombre:<10} ERROR: {error}")
            continue
        fechas.append(fecha)
        print(f"{recurso.nombre:<10} {fecha}  {recurso.megabytes:.0f} MB")

    if not recursos or len(fechas) < len(recursos):
        print("ERROR: no se pudieron leer todos los zips")
        return 1
    if esta_atrasado(max(fechas), datetime.now(HORA_ARGENTINA).date()):
        print(f"ERROR: el zip más nuevo es del {max(fechas)}")
        return 1
    print(f"OK: {len(fechas)} zips, del {min(fechas)} al {max(fechas)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
