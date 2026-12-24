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
| `stg_vigencias`, `stg_archivos`, `stg_productos`, `stg_sucursales`, `stg_ipc` | La de su origen; `stg_archivos`, por comercio y día | |
| `int_vigencias` | Vigencia | Le pone fin a las abiertas: valen hasta el último día que informó su comercio, no hasta hoy (R7) |
| `dim_cadenas` | Bandera | Nombres legibles, de [cadenas.csv](../dbt/seeds/cadenas.csv). Tres banderas de Changomás se llaman igual y son una sola cadena |
| `fct_cobertura_diaria` | Comercio y día | K17. Dice si informó y, si no, por qué. Unicoop figura, siempre con el archivo congelado: no se cuenta entre los 12 esperados |

## Tests

- **Conciliación:** se reconstruye cuántos precios había cada día a partir de `int_vigencias` y se compara con lo que contó la publicación. Coincide en los 21 días, del 2 al 22 de diciembre.
- **Banderas nuevas:** si aparece una que no está en `cadenas.csv`, falla y dice cuál es.
- **Claves únicas** en cada modelo, salvo en las vigencias.
- **Unitarios,** con datos armados a mano: el fin de una vigencia abierta y los motivos por los que falta un comercio.
- **Frescura:** avisa si pasan 2 días sin publicar y falla a los 3.

## Lo que falta

Región de cada sucursal (D-009), categorías de los productos (D-007), índice propio y su comparación con el IPC, precios entre cadenas, movimientos de precios y promociones. El detalle está en el [roadmap](roadmap.md).
