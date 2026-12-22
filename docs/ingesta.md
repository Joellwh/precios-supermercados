# Ingesta

**Fase:** 3 · **Código:** [src/descarga.py](../src/descarga.py), [src/conversion.py](../src/conversion.py), [src/carga.py](../src/carga.py), [src/ipc.py](../src/ipc.py) y [src/dolar.py](../src/dolar.py)

Cómo llegan los precios, el IPC y el dólar desde sus fuentes hasta una tabla que se puede consultar. Falta la publicación en MotherDuck.

## El recorrido de los precios

```
portal de SEPA ──(1)──> release del repo ──(2)──> Parquet ──(3)──> vistas en DuckDB
                 todos los días            zip a      un archivo     esquema crudo
                 a las 18:30               zip        por día
```

1. **Descarga.** El workflow [descarga diaria](../.github/workflows/descarga-diaria.yml) guarda cada zip original en una release por mes ([D-010](decisiones.md#d-010--copia-cruda-en-las-releases-del-repo)).
2. **Conversión.** Cada zip se convierte en tres Parquet. Toda línea que no se puede leer se cuenta.
3. **Control y registro.** El día entra solo si pasa los controles, y cada intento queda anotado.

## Cómo se usa

```powershell
python -m src.carga                 # carga todos los días que faltan
python -m src.carga --maximo 1      # solo el más viejo de los que faltan
python -m src.carga 2026-12-02      # vuelve a cargar ese día
```

Usa el zip de `data/raw` si está. Si no, lo baja de la release: unos 330 MB por día.

## Qué queda guardado

| Dónde | Qué tiene |
|---|---|
| `data/crudo/productos_AAAA-MM-DD.parquet` | Una fila por producto y sucursal, con todos los comercios, sin filtrar |
| `data/crudo/sucursales_AAAA-MM-DD.parquet` | Una fila por sucursal |
| `data/crudo/archivos_AAAA-MM-DD.parquet` | Una fila por bandera: fecha del pie del archivo, filas del comercio y filas ilegibles |
| `crudo.cargas`, en `data/precios.duckdb` | Una fila por intento de carga |
| `crudo.productos`, `crudo.sucursales` y `crudo.archivos` | Vistas sobre los Parquet, solo con los días cargados sin error |

Los datos crudos no se corrigen. Las reglas de [calidad de datos](02_calidad_datos.md) se aplican en dbt (Fase 4), para que siempre se pueda ver qué mandó cada cadena.

## Qué pasa si…

| Situación | Resultado |
|---|---|
| Se carga dos veces el mismo día | Los archivos se reemplazan. Las filas no se duplican y quedan dos intentos en `crudo.cargas`. |
| El zip está dañado, cambian las columnas o el día viene sin productos | El intento queda como `error`, con el motivo. Lo que había antes de ese día no se toca. |
| Se corta la luz en el medio | La conversión se hace en una carpeta aparte. Si el día no llegó a anotarse como `ok`, la próxima ejecución lo carga de nuevo. Puede quedar una carpeta `nuevo_…` en `data/crudo`, que se borra a mano. |
| Falla un día de varios | Los demás se cargan igual, y el comando termina con error para que se note. |
| Un comercio no informó | No es un error de la carga: se ve en `crudo.archivos` y lo avisa un test de dbt. |

## La tabla de control

| Columna | Qué dice |
|---|---|
| `fecha` | Día de los precios |
| `inicio`, `segundos` | Cuándo empezó el intento y cuánto tardó, con la descarga incluida |
| `resultado` | `ok` o `error` |
| `detalle` | El motivo, si falló |
| `comercios`, `filas`, `filas_ilegibles` | Lo que se leyó |

## El IPC

```powershell
python -m src.ipc
```

Baja [`serie_ipc_aperturas.csv`](https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_aperturas.csv) del INDEC y reemplaza la tabla `crudo.ipc`: una fila por categoría, mes y región, con el índice base diciembre de 2016. Cada intento queda en `crudo.cargas_ipc`.

- **Se reemplaza entera.** El INDEC publica toda la serie cada mes y puede corregir meses viejos. Son 31.200 filas: no hace falta cargar solo lo nuevo.
- **Todo o nada.** Va en una transacción. Si cambian las columnas, falta alguna de las 9 categorías que se comparan en alguna región, o la serie llega más corta o más vieja que la guardada, queda la anterior.
- **Hay 36 filas sin índice,** entre abril y julio de 2020, en ropa, calzado y restaurantes. Ninguna es una de las 9 categorías.
- **Contraste (2026-12-22):** las 30.886 variaciones mensuales que se pueden recalcular desde el índice coinciden con las que publica el INDEC.

## El dólar

Es el único paso manual, una vez por mes, porque el BCRA bloquea las consultas hechas desde Python ([D-015](decisiones.md)).

1. Abrir en el navegador [la serie del mayorista](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/5?desde=2026-11-01&limit=1000).
2. Guardarla con `Ctrl+S` como `dolar.json` en la carpeta `data`, reemplazando la anterior.
3. Cargarla:

```powershell
python -m src.dolar data/dolar.json
```

- **El link es siempre el mismo.** Trae toda la serie desde noviembre de 2026, el mes anterior al primer día de precios, y reemplaza la tabla `crudo.dolar`: una fila por día hábil. Si un mes se saltea, el siguiente lo completa.
- **Conviene hacerlo al empezar cada mes,** con el anterior cerrado: K07 usa el promedio mensual.
- **Todo o nada.** Si el archivo no es la serie del mayorista, está incompleto, o es más corto o más viejo que lo guardado, queda la serie anterior.
- **Límite:** la respuesta trae hasta 1.000 días hábiles, unos cuatro años. Después la carga avisa que el archivo está incompleto.
