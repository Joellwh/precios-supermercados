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

**Todos los días** lo corre GitHub Actions, con el destino `motherduck`: es el último trabajo de la [descarga diaria](../.github/workflows/descarga-diaria.yml), después de publicar los precios nuevos. Si un día no se pudo publicar, se calcula con los que hay. Si falla un control, la corrida queda en rojo, pero los resultados de las tablas que ya se escribieron quedan en la nube.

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
| `int_precios_cadena` | Mes, región, cadena y EAN | Mediana de las sucursales de la cadena, sin los precios absurdos contra las demás (R9) |
| `int_vigencias_encadenadas` | Vigencia de un producto de la canasta | Suma el precio de lista del día anterior, sin los saltos absurdos (R9) |
| `int_dias_comparables` | Comercio y día | Días en que el comercio informó ese día y el anterior |
| `int_cambios_precio` | Día, sucursal y EAN | Un renglón por cada cambio del precio de lista |
| `int_comparaciones_diarias` | Día, bandera y categoría | Cuántos precios se pudieron comparar con los del día anterior |
| `int_precios_diarios` | Día, bandera y categoría | Cuántos precios informó. Usa la misma cuenta que `int_comparaciones_diarias` (macro `contar_por_dia`) |
| `int_promociones_diarias` | Día, bandera, categoría y descuento | Cuántos precios estuvieron en promoción |
| `dim_cadenas` | Bandera | Nombres legibles, de [cadenas.csv](../dbt/seeds/cadenas.csv). Tres banderas de Changomás se llaman igual y son una sola cadena |
| `dim_sucursales` | Sucursal que informó algún precio | Región del IPC, según las coordenadas (D-009). Las provincias salen de [regiones.csv](../dbt/seeds/regiones.csv) y los 24 partidos del GBA, de [partidos_gba.csv](../dbt/seeds/partidos_gba.csv) |
| `dim_productos` | EAN que estuvo en la canasta algún mes | Categoría del IPC más votada (D-007). `acuerdo` es la parte de los votos que sacó, y `comparacion` dice si entra en el IPC comparable, según [categorias.csv](../dbt/seeds/categorias.csv) |
| `fct_ipc_comparable` | Mes, región y categoría | K05, con los pesos de [pesos_ipc.csv](../dbt/seeds/pesos_ipc.csv) y [pesos_regiones.csv](../dbt/seeds/pesos_regiones.csv) |
| `fct_indice_propio` | Mes, región, cadena y categoría | K01 a K04 y K06. `Todas`, `País` y `Total` son los agregados (D-018). `es_provisorio` marca el mes que todavía no terminó |
| `fct_dispersion_productos` | Mes, región y EAN | K08: precio y nombre de la cadena más barata y de la más cara |
| `fct_dispersion` | Mes, región y categoría | K08 del producto típico |
| `fct_posicion_precio` | Mes, región, cadena y categoría | K09 |
| `fct_movimientos_diarios` | Día, cadena y categoría | K10 a K12 |
| `fct_movimientos_mensuales` | Mes, cadena y categoría | K10 a K12 con todos los cambios del mes: una mediana mensual no sale de las diarias |
| `fct_promociones` | Día, cadena y categoría | K15 y K16. Distingue "sin promociones" de "no informa" |
| `fct_cobertura_diaria` | Comercio y día | K17. Dice si informó y, si no, por qué. Unicoop figura, siempre con el archivo congelado: no se cuenta entre los 12 esperados |

## Tests

- **Conciliación:** se reconstruye cuántos precios había cada día a partir de `int_vigencias` y se compara con lo que contó la publicación. Coincide en los 21 días, del 2 al 22 de diciembre.
- **Banderas nuevas:** si aparece una que no está en `cadenas.csv`, falla y dice cuál es.
- **Canasta sin códigos internos** (T07).
- **Productos sin clasificar:** falla si pasan del 2% de la canasta, porque faltan reglas.
- **Claves únicas** en cada modelo, salvo en las vigencias.
- **Unitarios,** con datos armados a mano: el fin de una vigencia abierta, la región de una sucursal, la canasta del mes, el voto de la categoría, cada paso del índice, los precios entre cadenas y los motivos por los que falta un comercio.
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

## Precios entre cadenas

Diciembre, con los precios de lista del 2 al 22 (el mes todavía no terminó).

**Cuánto cambia el precio de un mismo producto (K08).** En el GBA, el producto típico cuesta 15% más en la cadena más cara que en la más barata, y en uno de cada diez la diferencia es de 36% o más.

| Región | Diferencia típica | Uno de cada diez supera | Cadenas por producto |
|---|---|---|---|
| Pampeana | 23% | 53% | 10,6 |
| Patagonia | 18% | 43% | 7,4 |
| Noroeste | 16% | 41% | 6,8 |
| Cuyo | 15% | 38% | 7,0 |
| GBA | 15% | 36% | 9,0 |
| Noreste | 13% | 38% | 5,5 |

Las regiones no se comparan entre sí tal cual: con más cadenas es más fácil encontrar una muy cara o una muy barata.

**Qué cadena es más cara (K09).** En el GBA, contra las demás y en los productos que tienen en común:

| Cadena | Contra las demás | Productos |
|---|---|---|
| Carrefour Maxi | −10% | 4.081 |
| Changomás | −2% | 4.056 |
| SuperChangomás | −2% | 4.055 |
| Día | −1% | 2.524 |
| Carrefour Market | 0% | 4.895 |
| Hipermercado Carrefour | 0% | 5.214 |
| HiperChangomás | 0% | 4.057 |
| Coto | 0% | 5.089 |
| Cooperativa Obrera | +1% | 2.959 |
| Vea | +2% | 3.561 |
| Carrefour Express | +3% | 2.264 |
| Jumbo | +6% | 3.992 |
| Disco | +8% | 3.850 |

**Qué tan firme es el orden.** Cada cadena se compara en productos distintos. Repitiendo la cuenta solo con los 687 que venden diez de las cadenas grandes del GBA, los extremos no cambian: Changomás sigue siendo la más barata, y Jumbo y Disco las más caras. Las del medio, separadas por 1 o 2 puntos, sí cambian de lugar: ese orden no dice nada.

**Precios de lista:** una cadena con muchas promociones es más barata de lo que parece acá (D-006).

**Se revisó si alguna informa precios sin IVA,** porque Mariano Max figura 20% más barata en la región Pampeana y Carrefour Maxi, 10% en el GBA. No parece: sus precios contra las demás están repartidos y no juntos cerca de 0,83, que es lo que daría un IVA del 21%.

**Validación.** Con la misma copia de fechas corridas del índice, se recalculó todo por fuera de dbt: 2.650 productos por región desde los precios diarios originales, y las 1.545 posiciones en Python. Coinciden todos.

## Movimientos de precios

Del 3 al 22 de diciembre, con precios de lista. Son 3.042.393 cambios sobre 123 millones de comparaciones con el día anterior.

**Cada día cambia el 2,5% de los precios.** El 69% de los cambios son aumentos. La mitad de los aumentos supera el 5,1%, y la mitad de las bajas supera el 3,0%. No es parejo: hubo días de 0,3% y días de 6,4%.

| Cadena | Cambian por día | Son aumentos | Aumento típico | Baja típica |
|---|---|---|---|---|
| Carrefour Maxi | 5,5% | 51% | +7,7% | −9,3% |
| La Anónima | 3,8% | 50% | +5,7% | −3,9% |
| Día | 3,2% | 68% | +4,9% | −2,0% |
| Disco | 1,9% | 76% | +5,6% | −3,1% |
| Jumbo | 1,9% | 78% | +5,3% | −2,6% |
| Carrefour Express | 1,9% | 81% | +4,9% | −4,0% |
| Vea | 1,8% | 81% | +6,1% | −5,0% |
| Changomás | 1,6% | 94% | +5,4% | −3,6% |
| Hipermercado Carrefour | 1,5% | 68% | +5,8% | −5,3% |
| Coto | 1,4% | 95% | +7,0% | −5,3% |
| Carrefour Market | 1,3% | 77% | +6,0% | −5,3% |
| Cooperativa Obrera | 1,0% | 77% | +5,6% | −4,7% |

Están las cadenas con más de 2 millones de comparaciones, sin HiperChangomás, que da casi lo mismo que Changomás.

**Cuidado al leerlo:**

- **Una baja muchas veces no es una baja.** El 41% se deshizo antes del 22 de diciembre: el precio siguiente volvió al de antes, con un margen de 0,5%. En Día fue el 56% y en La Anónima el 39%. Se comportan como ofertas cargadas en el precio de lista. Por eso K13 pide que un aumento supere el máximo de los 14 días anteriores.
- **El total pesa a cada cadena por sus precios.** Día tiene el 38% de las comparaciones y el 48% de los cambios.
- **Son tres semanas.** No alcanza para decir qué día de la semana se remarca más.

**Validación.** Se contaron los cambios comparando los archivos originales de a dos días seguidos, sin usar vigencias: del 3 al 21 de diciembre coinciden todas las filas del mart diario.

## Promociones

Del 2 al 22 de diciembre, en los productos de la canasta. Es la parte de los precios con un valor en `promo1` menor que el de lista.

| Cadena | En promoción | Según el día | Descuento típico |
|---|---|---|---|
| Día | 18,0% | 9% a 22% | 25% |
| Cooperativa Obrera | 14,4% | 9% a 18% | 26% |
| La Anónima | 6,4% | 3% a 7% | 25% |
| Carrefour Express | 2,9% | 2% a 4% | 15% |
| Carrefour Market | 2,0% | siempre cerca de 2% | 20% |
| Hipermercado Carrefour | 1,9% | siempre cerca de 2% | 20% |
| Toledo | 1,2% | 0% a 3% | 35% |

Coto y Carrefour Maxi informan tan pocas (menos del 0,1%) que no se pueden usar.

- **Once cadenas no informan ninguna:** Jumbo, Disco, Vea, las tres de Changomás, California, Comodín, Maxi Comodín, Mariano Max y La Agrícola Regional. No quiere decir que no tengan: quedan como "no informa".
- **Esto no dice qué cadena tiene más promociones,** sino cuál las informa más. Algunas cargan la oferta en el precio de lista (ver [Movimientos de precios](#movimientos-de-precios)) y las de pagar con un banco o llevar varias unidades no se cuentan.
- **En Día las promociones van por semana:** los tres jueves saltaron a cerca del 20% de los precios, y los miércoles estuvieron en 9%. Por eso K15 se mira como serie y no en un solo día.

**Validación.** Se contaron de nuevo desde los archivos originales, del 2 al 21 de diciembre: coinciden las 6.626 filas del mart.

## Lo que falta

Variación del dólar (K07) y quién aumenta primero (K13 y K14, que necesitan meses de historia). El detalle está en el [roadmap](roadmap.md).
