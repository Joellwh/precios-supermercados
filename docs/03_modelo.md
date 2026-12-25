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
| `int_canasta` | Mes y EAN | Los productos que vendieron al menos 5 comercios en el mes (R3) |
| `int_descripciones` | Comercio y EAN | La descripción normalizada: mayúsculas, sin acentos ni signos, y sin lo que confunde ("S/AZUCAR", "SAB. QUESO") |
| `int_textos_clasificados` | Texto distinto | La categoría que le dan las reglas de [reglas_categorias.csv](../dbt/seeds/reglas_categorias.csv), y qué parte del texto la decidió |
| `int_comercios_por_mes` | Mes y comercio | Los que entran en el índice de ese mes (R8) |
| `int_precios_mensuales` | Mes, sucursal y EAN | Precio del mes: media geométrica de los días con dato |
| `int_variaciones_producto` | Mes, cadena, región y EAN | Cada sucursal contra sí misma el mes anterior, sin las variaciones absurdas (R9) |
| `int_variaciones_categoria` | Mes, región, cadena y categoría | Media geométrica de los productos |
| `dim_cadenas` | Bandera | Nombres legibles, de [cadenas.csv](../dbt/seeds/cadenas.csv). Tres banderas de Changomás se llaman igual y son una sola cadena |
| `dim_sucursales` | Sucursal que informó algún precio | Región del IPC, según las coordenadas (D-009). Las provincias salen de [regiones.csv](../dbt/seeds/regiones.csv) y los 24 partidos del GBA, de [partidos_gba.csv](../dbt/seeds/partidos_gba.csv) |
| `dim_productos` | EAN que estuvo en la canasta algún mes | Categoría del IPC más votada (D-007). `acuerdo` es la parte de los votos que sacó, y `comparacion` dice si entra en el IPC comparable, según [categorias.csv](../dbt/seeds/categorias.csv) |
| `fct_ipc_comparable` | Mes, región y categoría | K05, con los pesos de [pesos_ipc.csv](../dbt/seeds/pesos_ipc.csv) y [pesos_regiones.csv](../dbt/seeds/pesos_regiones.csv) |
| `fct_indice_propio` | Mes, región, cadena y categoría | K01 a K04 y K06. `Todas`, `País` y `Total` son los agregados (D-018). `es_provisorio` marca el mes que todavía no terminó |
| `fct_cobertura_diaria` | Comercio y día | K17. Dice si informó y, si no, por qué. Unicoop figura, siempre con el archivo congelado: no se cuenta entre los 12 esperados |

## Tests

- **Conciliación:** se reconstruye cuántos precios había cada día a partir de `int_vigencias` y se compara con lo que contó la publicación. Coincide en los 21 días, del 2 al 22 de diciembre.
- **Banderas nuevas:** si aparece una que no está en `cadenas.csv`, falla y dice cuál es.
- **Canasta sin códigos internos** (T07).
- **Productos sin clasificar:** falla si pasan del 2% de la canasta, porque faltan reglas.
- **Claves únicas** en cada modelo, salvo en las vigencias.
- **Unitarios,** con datos armados a mano: el fin de una vigencia abierta, la región de una sucursal, la canasta del mes, el voto de la categoría, cada paso del índice y los motivos por los que falta un comercio.
- **Precios positivos** (T06) y **variaciones dentro de los límites** (T11).
- **IPC completo:** cada mes tiene las 9 categorías y el total en todas las regiones.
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

## Productos por categoría

Canasta de diciembre, con los precios del 2 al 22:

| Comparación con el IPC | Categoría | Productos |
|---|---|---|
| Directa | Bebidas alcohólicas | 674 |
| Directa | Pan y cereales | 659 |
| Directa | Leche, productos lácteos y huevos | 442 |
| Directa | Aguas, gaseosas y jugos | 385 |
| Directa | Azúcar, dulces, chocolate y golosinas | 391 |
| Directa | Café, té, yerba y cacao | 241 |
| Directa | Aceites, grasas y manteca | 66 |
| Solo referencia | Cuidado personal | 1.358 |
| Solo referencia | Limpieza y conservación del hogar | 645 |
| Fuera | Salsas, mascotas, carnes, verduras y otras | 805 |
| Fuera | Sin clasificar | 1 |
| | **Total** | **5.667** |

La mitad de la canasta (2.858 productos) entra en la comparación directa. En el 90% de los productos, todas las descripciones que alguna regla reconoce votan lo mismo.

Eso mide si las reglas son consistentes, no si aciertan. Para eso se revisó una [muestra](muestra_categorias.csv) de 200 productos al azar, uno por uno, comparando la descripción con la COICOP: **198 están bien (99%)**. Con una muestra de ese tamaño, el porcentaje real está entre 96% y 99,7% (intervalo de confianza del 95%).

- **Un error:** los purés de fruta Zummy estaban fuera de la comparación y van con dulces y mermeladas. Se corrigió la regla, que afectaba a 8 productos. El 99% es de antes de corregirla.
- **Una duda:** el café con leche listo para tomar puede ir como lácteo o como café. Quedó como lácteo y cuenta como error.

La revisión usó el mismo criterio con el que se escribieron las reglas, no el de otra persona: puede no ver un error de criterio.

## El índice propio

`fct_indice_propio` está vacía hasta que haya dos meses completos: la primera variación va a ser la de enero de 2027 contra diciembre. Los umbrales (R8 y R9) son variables de [dbt_project.yml](../dbt/dbt_project.yml).

**Cómo se validó sin tener dos meses.** Se corrieron las fechas de una copia 11 días hacia atrás, para que los precios del 2 al 21 de diciembre quedaran repartidos en dos "meses" de 10 días. Con eso se compararon dos cálculos:

| Qué | Por fuera de dbt | Resultado |
|---|---|---|
| Variación de cada producto por cadena y región | Desde los 36 millones de precios diarios originales de 1 de cada 8 códigos, sin usar las vigencias | 28.919 iguales de 28.919 |
| Índice de cada mes, región, cadena y categoría | En Python, a partir de las variaciones por producto | 960 series iguales de 960 |

El encadenado de tres meses y las series con un mes faltante se prueban con datos armados a mano. Los números de esa copia no son un resultado: son 10 días contra 10 días.

**Pesos del INDEC.** Se leyeron del PDF de la metodología y se comprobaron contra sus propios índices: sumando las 12 divisiones sale el nivel general de cada región, con una diferencia máxima de 0,04% entre 2016 y noviembre de 2026.

## Lo que falta

Variación del dólar (K07), precios entre cadenas, movimientos de precios y promociones. El detalle está en el [roadmap](roadmap.md).
