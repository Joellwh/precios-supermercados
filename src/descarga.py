"""Baja los zips de SEPA que todavía no se guardaron.

    python -m src.descarga <carpeta> [--guardadas archivo] [--maximo N]

Cada zip se baja entero a un archivo temporal, se controla que el tamaño sea el
anunciado, que el zip esté sano (CRC de cada archivo de adentro) y que su fecha
sea la que se leyó al principio. Recién entonces se guarda como
`sepa_AAAA-MM-DD.zip`. Si algo falla, se reintenta desde cero: el portal no
permite retomar una descarga cortada (docs/riesgos.md). Las consultas previas (qué
zips hay y de qué fecha es cada uno) también se reintentan.

`--guardadas` es un archivo con una fecha por línea: las que ya están guardadas
en otro lado y no hace falta bajar.
"""

import argparse
import http.client
import json
import sys
import time
import urllib.request
import zipfile
from collections.abc import Callable
from datetime import date
from pathlib import Path

from src.sepa import BYTES_DEL_PRINCIPIO, URL_DATASET, fecha_del_zip, leer, recursos_zip

ESPERA_SEGUNDOS = 120
INTENTOS = 5
INTENTOS_FECHA = 2  # son siete zips: con más, un portal caído agota el tiempo de la ejecución
PAUSA_ENTRE_INTENTOS = 30
BLOQUE = 1024 * 1024
ERRORES_DEL_PORTAL = (OSError, ValueError, http.client.HTTPException, zipfile.BadZipFile)


def reintentar[T](
    accion: Callable[[], T],
    que: str,
    intentos: int = INTENTOS,
    pausa: float = PAUSA_ENTRE_INTENTOS,
) -> T:
    """Repite `accion` hasta que salga bien, con una espera cada vez más larga."""
    for intento in range(1, intentos + 1):
        try:
            return accion()
        except ERRORES_DEL_PORTAL as error:
            print(f"  intento {intento} de {intentos} falló: {error}", flush=True)
        if intento < intentos:
            time.sleep(pausa * intento)
    raise OSError(f"no se pudo {que}")


def nombre_del_archivo(fecha: date) -> str:
    return f"sepa_{fecha.isoformat()}.zip"


def leer_guardadas(texto: str) -> set[date]:
    return {date.fromisoformat(linea.strip()) for linea in texto.splitlines() if linea.strip()}


def controlar_zip(ruta: Path, fecha: date) -> int:
    """Controla un zip bajado y devuelve cuántos comercios trae. Falla si está dañado."""
    with zipfile.ZipFile(ruta) as z:
        dañado = z.testzip()
        if dañado is not None:
            raise ValueError(f"el archivo {dañado} llegó dañado")
        carpetas = {nombre.split("/")[0] for nombre in z.namelist()}
        comercios = [n for n in z.namelist() if n.lower().endswith(".zip")]
    if carpetas != {fecha.isoformat()}:
        raise ValueError(f"se esperaba la carpeta {fecha}, el zip trae {sorted(carpetas)}")
    if not comercios:
        raise ValueError("el zip no trae ningún comercio")
    return len(comercios)


def bajar(url: str, destino: Path, abrir: Callable = urllib.request.urlopen) -> None:
    """Baja `url` entera a `destino` y controla que llegue el tamaño anunciado."""
    with abrir(url, timeout=ESPERA_SEGUNDOS) as respuesta, destino.open("wb") as archivo:
        anunciado = respuesta.headers.get("Content-Length")
        recibido = 0
        while bloque := respuesta.read(BLOQUE):
            archivo.write(bloque)
            recibido += len(bloque)
    if anunciado is not None and recibido != int(anunciado):
        raise OSError(f"llegaron {recibido} bytes de {anunciado}")


def bajar_y_controlar(
    url: str,
    fecha: date,
    carpeta: Path,
    abrir: Callable = urllib.request.urlopen,
    intentos: int = INTENTOS,
    pausa: float = PAUSA_ENTRE_INTENTOS,
) -> Path:
    """Baja el zip de `fecha` con reintentos y lo guarda solo si pasa los controles."""
    final = carpeta / nombre_del_archivo(fecha)
    temporal = final.with_suffix(".parcial")

    def intentar() -> int:
        try:
            bajar(url, temporal, abrir)
            comercios = controlar_zip(temporal, fecha)
            temporal.replace(final)
            return comercios
        finally:
            temporal.unlink(missing_ok=True)

    comercios = reintentar(intentar, f"bajar el zip del {fecha}", intentos, pausa)
    print(f"  ok: {final.stat().st_size / 1e6:.0f} MB, {comercios} comercios", flush=True)
    return final


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Baja los zips de SEPA que faltan.")
    parser.add_argument("carpeta", type=Path)
    parser.add_argument("--guardadas", type=Path, help="archivo con una fecha por línea")
    parser.add_argument("--maximo", type=int, help="bajar como mucho esta cantidad")
    args = parser.parse_args(argumentos)

    args.carpeta.mkdir(parents=True, exist_ok=True)
    guardadas = leer_guardadas(args.guardadas.read_text()) if args.guardadas else set()
    guardadas |= {date.fromisoformat(p.stem[5:]) for p in args.carpeta.glob("sepa_*.zip")}

    try:
        recursos = reintentar(
            lambda: recursos_zip(json.loads(leer(URL_DATASET))), "consultar el portal"
        )
    except OSError as error:
        print(f"ERROR: {error}")
        return 1

    pendientes, errores = [], 0
    for recurso in recursos:
        try:
            fecha = reintentar(
                lambda url=recurso.url: fecha_del_zip(leer(url, BYTES_DEL_PRINCIPIO)),
                f"leer la fecha de {recurso.nombre}",
                INTENTOS_FECHA,
            )
        except OSError as error:
            print(f"ERROR: {error}")
            errores += 1
            continue
        if fecha in guardadas:
            print(f"{recurso.nombre}: {fecha} ya estaba guardado")
        else:
            pendientes.append((fecha, recurso))

    pendientes.sort(key=lambda par: par[0])
    for fecha, recurso in pendientes[: args.maximo]:
        print(f"{recurso.nombre}: bajando {fecha} ({recurso.megabytes:.0f} MB)", flush=True)
        try:
            bajar_y_controlar(recurso.url, fecha, args.carpeta)
        except OSError as error:
            print(f"ERROR: {error}")
            errores += 1
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
