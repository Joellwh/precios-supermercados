# Ingesta

**Fase:** 3 · **Código:** [src/descarga.py](../src/descarga.py), [src/conversion.py](../src/conversion.py), [src/carga.py](../src/carga.py), [src/ipc.py](../src/ipc.py), [src/dolar.py](../src/dolar.py) y [src/publicacion.py](../src/publicacion.py)

Cómo llegan los precios, el IPC y el dólar desde sus fuentes hasta una tabla que se puede consultar, en la PC y en MotherDuck.

## El recorrido de los precios

```
portal de SEPA ──(1)──> release del repo ──(2)──> Parquet ──(3)──> vistas en DuckDB
                 todos los días            zip a      un archivo     esquema crudo
                 a las 6:30                zip        por día
                 y a las 18:30
```

1. **Descarga.** El workflow [descarga diaria](../.github/workflows/descarga-diaria.yml) guarda cada zip original en una release por mes ([D-010](decisiones.md#d-010--copia-cruda-en-las-releases-del-repo)). Corre dos veces por día por si el portal está caído en una de las dos; si no hay nada nuevo, no baja nada. GitHub suele arrancarla varias horas después del horario pedido.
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

Los Parquet no se corrigen. Las reglas de [calidad de datos](02_calidad_datos.md) se aplican en dbt (Fase 4), para que siempre se pueda ver qué mandó cada cadena.

## Qué pasa si…

| Situación | Resultado |
|---|---|
| Se carga dos veces el mismo día | Los archivos se reemplazan. Las filas no se duplican y quedan dos intentos en `crudo.cargas`. |
| El zip está dañado, cambian las columnas o el día viene sin productos | El intento queda como `error`, con el motivo. Lo que había antes de ese día no se toca. |
| Se corta la luz en el medio | La conversión se hace en una carpeta aparte. Si el día no llegó a anotarse como `ok`, la próxima ejecución lo carga de nuevo. Puede quedar una carpeta `nuevo_…` en `data/crudo`, que se borra a mano. |
| Falla un día de varios | Los demás se cargan igual, y el comando termina con error para que se note. |
| Un comercio no informó | No es un error de la carga: se ve en `crudo.archivos` y lo avisa un test de dbt. |

## Los días 10 al 14 de diciembre

El portal ya los había pisado cuando empezó la descarga diaria. Salen del [archivo comunitario](https://github.com/catdevnull/sepa-precios-metadata), que guarda los mismos CSV comprimidos de otra forma. Se rearmaron con la estructura del portal (un zip por comercio adentro del zip del día), así que **el contenido es el original y el envoltorio no**.

- **Antes de usarlos** se comparó el 9 de diciembre, que se había bajado del portal: los 48 CSV coinciden en tamaño y CRC.
- **Después de rearmarlos** se leyó entero cada CSV de cada zip y se comparó con el del archivo comunitario.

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

## La ubicación de las sucursales

```powershell
python -m src.ubicaciones
```

Pregunta a la [API Georef](https://apis.datos.gob.ar/georef/api/) del Estado en qué provincia y partido cae cada sucursal, y lo guarda en `crudo.ubicaciones` de la nube. La región del IPC se asigna después, en dbt ([D-009](decisiones.md)).

- **Consulta solo lo nuevo:** una fila por par de coordenadas. La primera vez fueron 3.030; si no hay sucursales nuevas, no consulta nada.
- **Corre todos los días** después de la publicación. Si Georef no responde, los precios se publican igual y se reintenta en la ejecución siguiente. Mientras tanto, la sucursal nueva queda "Sin ubicar".

## La publicación en MotherDuck

```powershell
python -m src.publicacion                               # los días que faltan, el IPC y el dólar
python -m src.publicacion --destino data/nube.duckdb    # lo mismo en un archivo, para probar
```

Necesita el token en la variable `MOTHERDUCK_TOKEN`. En GitHub Actions corre todos los días después de la descarga, con el token guardado como secreto del repo. Si un día todavía no se convirtió, lo carga primero.

En el esquema `crudo` de la nube quedan:

| Tabla | Qué tiene |
|---|---|
| `vigencias` | Una fila por período en que no cambió el precio de lista ni la promoción de un producto en una sucursal |
| `catalogo_productos`, `catalogo_sucursales` | La última descripción informada de cada uno |
| `archivos` | Los archivos de cada día. `informo` dice si ese comercio se usó en las vigencias: queda en falso si no es un supermercado o si su archivo está congelado |
| `publicaciones` | Una fila por día publicado: precios, vigencias abiertas, reabiertas y cerradas, y cuánto tardó |
| `ipc`, `dolar` | Copia de las tablas de la PC |

**Cómo se lee una vigencia.** Un producto que costó $100 del 2 al 5, faltó el 6 y volvió a $100 es una sola fila: `desde` = 2, `hasta` vacío, `sin_dato` = [6]. `hasta` vacío quiere decir que estaba en el último archivo de su comercio. El precio vale para los días en que el comercio informó, entre `desde` y `hasta`, menos los de `sin_dato`.

**Las reglas** ([D-016](decisiones.md)):
- Una fila se cierra el día que el precio cambia o el producto falta. Si vuelve con el mismo precio antes de 7 días con datos de su comercio, se reabre la misma fila ([D-012](decisiones.md#d-012--un-precio-se-cierra-recién-a-los-7-días-de-ausencia)).
- Si el comercio no informó, sus filas no se tocan.
- Solo entran supermercados, productos con EAN y precios mayores que cero, sin archivos congelados.
- Si un producto viene repetido en una sucursal, queda el precio más bajo.
- Los días van en orden, desde el 2026-12-02. Un día que aparece tarde no se agrega: hay que borrar las tablas y publicar todo de nuevo. Por eso, si falta uno en el medio, la publicación se frena ahí y termina con error. Si ese día no se va a recuperar, se sigue sin él desde la PC con `--saltear 2026-12-23` (la fecha que falte).
- Cada día entra en una transacción, que se confirma solo si las vigencias abiertas son tantas como los precios del día.

**Contraste (2026-12-22):** con los 8 días del 2 al 9 publicados en un archivo local, se reconstruyó cada día desde las vigencias para 4 de cada 100 EAN. Los 4.639.167 precios coinciden con los Parquet originales, con su promoción y sin que falte ni sobre ninguno.

**Primera publicación (2026-12-22):** los 20 días del 2 al 21 se publicaron desde la PC en unas dos horas y quedaron en 23.277.162 vigencias. Después se bajó una copia de la nube y se comparó con los Parquet: la cantidad de precios coincide en los 20 días, y los 11.149.255 precios de 4 de cada 100 EAN son iguales, con su promoción. El IPC también.

**Cuánto tarda.** El plan gratuito tiene, además de las 10 horas por mes, un límite de [20 minutos de CPU por día](https://motherduck.com/docs/about-motherduck/billing/managing-billing/), que se recupera de a poco a lo largo de 24 horas. Al agotarse no cobra ni corta: las consultas siguen, mucho más lentas. Pasó durante la primera publicación: cada día tardó entre 80 y 601 segundos, y los últimos, cerca de 5 minutos. El workflow corta a los 60 minutos, así que un día debería entrar aun con el límite agotado (falta verlo en GitHub Actions); para publicar muchos juntos conviene la PC.
