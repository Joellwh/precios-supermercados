import io
import zipfile
from datetime import date

import duckdb
import pytest

from src.conversion import COLUMNAS_PRODUCTOS, convertir_dia, fecha_del_pie, leer_filas

PIE = "\r\n\r\nÚltima actualización: 2026-12-01T03:59:59-03:00\r\n"


def test_leer_filas_une_las_cortadas_y_saltea_blancos_y_pie():
    texto = (
        "\ufeffa|b|c\r\n1|x|2\r\n3|calle\r\n larga|4\r\n\x00\r\nUltima actualizacion: 2025-06-11"
    )
    assert leer_filas(texto, 3) == ([["1", "x", "2"], ["3", "calle larga", "4"]], 1)


def test_leer_filas_falla_si_sobran_o_faltan_columnas():
    with pytest.raises(ValueError, match="4 columnas"):
        leer_filas("a|b|c\n1|2|3|4", 3)
    with pytest.raises(ValueError, match="incompleta"):
        leer_filas("a|b|c\n1|2", 3)


def test_fecha_del_pie_con_y_sin_tilde():
    assert fecha_del_pie("..." + PIE) == date(2026, 12, 1)
    assert fecha_del_pie("Ultima Actualizacion: 2025-06-11T21:00:01-03:00\n") == date(2025, 6, 11)
    assert fecha_del_pie("sin pie") is None


def crear_zip(ruta, filas_productos):
    interno = io.BytesIO()
    with zipfile.ZipFile(interno, "w") as z:
        z.writestr("comercio.csv", "a|b|c|d|e|f|g|h\r\n5|1|30|Sol SA|El Sol||2026|1.0" + PIE)
        sucursal = "|".join(
            ["5", "1", "9", "Centro", "Super", "", "", "-34.6", "-58.4"] + [""] * 12
        )
        z.writestr("Sucursales.csv", "|".join(["x"] * 21) + "\r\n" + sucursal + PIE)
        z.writestr(
            "productos.csv", "\r\n".join(["|".join(COLUMNAS_PRODUCTOS), *filas_productos]) + PIE
        )
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("2026-12-02/sepa_5.zip", interno.getvalue())


def test_convertir_dia_no_pierde_filas_y_cuenta_las_ilegibles(tmp_path):
    crear_zip(
        tmp_path / "sepa_2026-12-02.zip",
        [
            '5|1|9|0779|1|TV 32" LED|1|UN|Sol|100.50|100.50|1|UN||||',
            "5|1|9|0780|1|Yerba|1|KG|Sol|4000|4000|1|KG|3500|Oferta||",
            "5|1|9|0781|1|cortada",
        ],
    )
    salida = tmp_path / "salida"
    convertir_dia(tmp_path / "sepa_2026-12-02.zip", salida)

    def leer(tabla, columnas):
        archivo = (salida / f"{tabla}_2026-12-02.parquet").as_posix()
        return duckdb.sql(f"SELECT {columnas} FROM '{archivo}' ORDER BY ALL").fetchall()

    assert leer("productos", "id_producto, descripcion, precio_lista, precio_unitario_promo1") == [
        ("0779", 'TV 32" LED', 100.5, None),
        ("0780", "Yerba", 4000.0, 3500.0),
    ]
    assert leer("sucursales", "id_sucursal, latitud, provincia") == [(9, -34.6, None)]
    assert leer("archivos", "bandera, actualizado, filas, filas_ilegibles") == [
        ("El Sol", date(2026, 12, 1), 2, 1)
    ]
    assert len(list(salida.iterdir())) == 3  # no quedan temporales


def test_convertir_dia_falla_si_cambian_las_columnas(tmp_path, monkeypatch):
    crear_zip(tmp_path / "sepa_2026-12-02.zip", [])
    monkeypatch.setattr("src.conversion.COLUMNAS_PRODUCTOS", ["otra"])
    with pytest.raises(ValueError, match="cambiaron las columnas"):
        convertir_dia(tmp_path / "sepa_2026-12-02.zip", tmp_path / "salida")
    assert not list((tmp_path / "salida").iterdir())
