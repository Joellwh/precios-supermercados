import io
import zipfile

import pytest

from src.conversion import COLUMNAS_PRODUCTOS

PIE = "\r\n\r\nÚltima actualización: 2026-12-01T03:59:59-03:00\r\n"


@pytest.fixture
def crear_zip():
    """Función que arma un zip diario con un comercio, una sucursal y los productos dados.

    Con `con_sucursales=False`, el archivo de sucursales trae solo el encabezado y el pie.
    """

    def crear(ruta, filas_productos, con_sucursales=True):
        fecha = ruta.stem.removeprefix("sepa_")
        sucursal = ["5", "1", "9", "Centro", "Super", "", "", "-34.6", "-58.4"] + [""] * 12
        encabezado = "|".join(COLUMNAS_PRODUCTOS)
        interno = io.BytesIO()
        with zipfile.ZipFile(interno, "w") as z:
            z.writestr("comercio.csv", "a|b|c|d|e|f|g|h\r\n5|1|30|Sol SA|El Sol||2026|1.0" + PIE)
            filas = ["|".join(["x"] * 21), *(["|".join(sucursal)] if con_sucursales else [])]
            z.writestr("Sucursales.csv", "\r\n".join(filas) + PIE)
            z.writestr("productos.csv", "\r\n".join([encabezado, *filas_productos]) + PIE)
        with zipfile.ZipFile(ruta, "w") as z:
            z.writestr(f"{fecha}/sepa_5.zip", interno.getvalue())
        return ruta

    return crear
