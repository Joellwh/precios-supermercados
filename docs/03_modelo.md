# Modelo de datos

**Fase:** 4 · **Estado:** en curso (2026-12-24) · **Reglas:** [requerimientos](01_requerimientos.md#5-reglas-de-negocio) · **KPIs:** [diccionario](kpi_diccionario.md)

Cómo se transforman los precios publicados en las tablas que lee el tablero.

## Dónde corre cada cosa

```
MotherDuck: crudo  ──→  dbt, en la máquina que lo corre  ──→  MotherDuck: marts
(vigencias, IPC…)       staging e intermediate                 (tablas finales)
```

dbt lee las vigencias de la nube una sola vez, calcula en un archivo local y sube solo los resultados ([D-017](decisiones.md)). Hay dos destinos, con los mismos modelos:

| Destino | De dónde lee y dónde publica | Para qué |
|---|---|---|
| `dev` | `data/nube.duckdb`, un archivo con la misma forma que la nube | Desarrollar sin gastar cómputo |
| `motherduck` | `md:precios_supermercados` | Publicar |

```powershell
python -m src.publicacion --destino data/nube.duckdb   # arma la copia para desarrollar
python -m src.ubicaciones --destino data/nube.duckdb   # le suma la ubicación de las sucursales
cd dbt
dbt build --profiles-dir .                             # modelos y tests, en la PC
dbt build --profiles-dir . --target motherduck         # lo mismo, contra la nube
dbt source freshness --profiles-dir . --target motherduck
```

Si los datos no están en la carpeta `data` del repo, la variable `DATOS` dice dónde.

## Capas

| Capa | Dónde queda | Qué hace |
|---|---|---|
| `staging` | Vistas locales | Una por tabla de origen: nombres claros y espacios de más. Sin reglas de negocio, salvo marcar los códigos internos (R3) |
| `intermediate` | Tablas locales | Reglas que usan varios KPIs |
| `marts` | Tablas en la nube | Dimensiones y KPIs para el tablero |

## Modelos

| Modelo | Una fila por | Notas |
|---|---|---|
| `stg_vigencias`, `stg_archivos`, `stg_productos`, `stg_sucursales`, `stg_ubicaciones`, `stg_ipc` | La de su origen; `stg_archivos`, por comercio y día | |
| `int_vigencias` | Vigencia | Le pone fin a las abiertas: valen hasta el último día que informó su comercio, no hasta hoy (R7) |
| `dim_cadenas` | Bandera | Nombres legibles, de [cadenas.csv](../dbt/seeds/cadenas.csv). Tres banderas de Changomás se llaman igual y son una sola cadena |
| `dim_sucursales` | Sucursal que informó algún precio | Región del IPC, según las coordenadas (D-009). Las provincias salen de [regiones.csv](../dbt/seeds/regiones.csv) y los 24 partidos del GBA, de [partidos_gba.csv](../dbt/seeds/partidos_gba.csv) |
| `fct_cobertura_diaria` | Comercio y día | K17. Dice si informó y, si no, por qué. Unicoop figura, siempre con el archivo congelado: no se cuenta entre los 12 esperados |

## Tests

- **Conciliación:** se reconstruye cuántos precios había cada día a partir de `int_vigencias` y se compara con lo que contó la publicación. Coincide en los 21 días, del 2 al 22 de diciembre.
- **Banderas nuevas:** si aparece una que no está en `cadenas.csv`, falla y dice cuál es.
- **Claves únicas** en cada modelo, salvo en las vigencias.
- **Unitarios,** con datos armados a mano: el fin de una vigencia abierta, la región de una sucursal y los motivos por los que falta un comercio.
- **Frescura:** avisa si pasan 2 días sin publicar y falla a los 3.

## Sucursales por región

Al 22 de diciembre de 2026, contando las que informaron algún precio desde el 2:

| Región | Sucursales | Comercios |
|---|---|---|
| GBA | 1.393 | 6 |
| Pampeana | 675 | 10 |
| Patagonia | 217 | 6 |
| Noroeste | 125 | 6 |
| Cuyo | 103 | 5 |
| Noreste | 44 | 6 |
| Sin ubicar | 12 | 5 |

Las 12 sin ubicar son las 3 tiendas web y las 9 que no figuran en el listado ([Q06](02_calidad_datos.md)). Cuentan para la cadena, no para las regiones.

## Lo que falta

Categorías de los productos (D-007), índice propio y su comparación con el IPC, precios entre cadenas, movimientos de precios y promociones. El detalle está en el [roadmap](roadmap.md).
