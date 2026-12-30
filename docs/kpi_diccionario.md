# Diccionario de KPIs

**Fase:** 1 · **Estado:** aprobado (2026-12-20), umbrales y valores ajustados en la [Fase 2](02_calidad_datos.md) · **Requerimientos:** [01_requerimientos.md](01_requerimientos.md)

Cada KPI tiene una única definición. El código (K01, K02…) es el que se usa en los requerimientos, en los modelos de dbt y en los tests.

## Cómo leer este documento

- **Granularidad:** el nivel más fino en el que el KPI tiene sentido.
- **Valor de la muestra:** calculado con los archivos del 2 al 9 de diciembre de 2026. Sirve para saber qué orden de magnitud esperar, **no es un resultado del proyecto**. K08 a K12, K15 y K16 salen de los [modelos](03_modelo.md#precios-entre-cadenas) y tienen más días, sin Unicoop, que manda un archivo congelado (D-011).
- **Cadena** es la bandera y **comercio** es la empresa (regla R2).

---

## Inflación

| Código | KPI | Fórmula | Granularidad | Valor de la muestra |
|---|---|---|---|---|
| **K01** | Índice propio | Índice encadenado de los [requerimientos, sección 6](01_requerimientos.md#6-método-del-índice-propio). Base 100 = primer mes. | Mes × categoría × región × cadena | Necesita dos meses |
| **K02** | Inflación propia mensual | K01 del mes / K01 del mes anterior − 1 | Igual que K01 | Necesita dos meses |
| **K03** | Inflación propia acumulada | K01 del mes / K01 de diciembre del año anterior − 1 | Igual que K01 | Necesita dos meses |
| **K04** | Inflación propia interanual | K01 del mes / K01 de 12 meses antes − 1. Vacío si falta ese mes. | Igual que K01 | Necesita 13 meses |
| **K05** | IPC comparable | Índices del INDEC de las siete categorías de comparación directa, sumados con los pesos del IPC | Mes × región | +1,6% mensual y +24,7% interanual en noviembre de 2026, en todo el país |
| **K06** | Brecha contra el IPC | K02 − variación mensual de K05, en puntos porcentuales. Por categoría, contra el índice del INDEC de esa categoría. | Mes × categoría × región | Necesita dos meses |
| **K07** | Variación del dólar | Promedio mensual del tipo de cambio mayorista del BCRA / el del mes anterior − 1 | Mes | Se calcula en la Fase 4 |

## Precios entre cadenas

| Código | KPI | Fórmula | Granularidad | Valor de la muestra |
|---|---|---|---|---|
| **K08** | Dispersión de un producto | Precio más alto / precio más bajo entre cadenas, con el precio del mes y la mediana de las sucursales de cada una ([D-019](decisiones.md#d-019--las-diferencias-entre-cadenas-se-miden-por-mes)). Solo productos de la canasta. Se resume con la mediana de los productos. | Mes × producto × región | 1,15 en el GBA (del 2 al 22 de diciembre): la cadena más cara cobra 15% más que la más barata. En uno de cada diez productos, 36% más o todavía más. |
| **K09** | Posición de precio | Precio de la cadena / media geométrica de las demás, promediado (media geométrica) sobre los productos que tienen en común. 1,05 = 5% más cara. | Mes × cadena × región × categoría | De 0,90 (Carrefour Maxi) a 1,08 (Disco) en el GBA, del 2 al 22 de diciembre |

## Movimientos de precios

| Código | KPI | Fórmula | Granularidad | Valor de la muestra |
|---|---|---|---|---|
| **K10** | Frecuencia de cambio | Precios de lista distintos a los del día anterior / precios presentes los dos días, en la misma sucursal. Solo productos de la canasta. Un cambio de más del doble o de menos de la mitad no cuenta (R9) | Día × cadena × categoría, y mes | 2,47% por día (del 3 al 22 de diciembre); entre 0,28% y 6,44% según el día |
| **K11** | % de cambios que son aumentos | Cambios hacia arriba / total de cambios | Día × cadena × categoría, y mes | 69% |
| **K12** | Tamaño del cambio | Mediana de precio nuevo / precio anterior − 1, por separado para subas y bajas | Día × cadena × categoría, y mes | +5,1% las subas y −3,0% las bajas |
| **K13** | Liderazgo en aumentos | De los episodios en los que participa una cadena, % en los que aumentó primero | Trimestre × cadena × categoría | Necesita meses de historia |
| **K14** | Días de demora | Mediana de días entre el primer aumento de un episodio y el de cada cadena que siguió | Trimestre × cadena × categoría | Necesita meses de historia |

**Qué es un episodio (K13 y K14).** El mismo producto aumenta en al menos 3 cadenas de comercios distintos en 14 días. Una cadena "aumenta" el día en que su precio sube 1% o más y supera el máximo de los 14 días anteriores: así, volver al precio normal después de una oferta no cuenta como aumento. Además, la suba tiene que mantenerse 3 días: en Día, el 29% se deshace antes. Si dos aumentan el mismo día, comparten el primer lugar. Los umbrales están en [D-013](decisiones.md#d-013--umbrales-fijados-antes-de-ver-el-índice).

Que una cadena aumente primero no prueba que las demás la copien: puede ser que el proveedor les haya aumentado a todas.

## Promociones

| Código | KPI | Fórmula | Granularidad | Valor de la muestra |
|---|---|---|---|---|
| **K15** | % de productos en promoción | Filas con un precio en `promo1` menor que el de lista / total de filas. Solo productos de la canasta y cadenas que informan promociones | Día × cadena × categoría | De 1,2% (Toledo) a 18,0% (Día), del 2 al 22 de diciembre, sin contar a Coto y Carrefour Maxi, que casi no informan |
| **K16** | Descuento mediano | Mediana de 1 − `promo1` / precio de lista, entre las filas en promoción | Día × cadena × categoría | 25% en Día y en La Anónima, 20% en Hipermercado Carrefour (el día del medio, del 2 al 22 de diciembre) |

- **No se mezcla con `promo2`.** Día pone ahí combinaciones como 4x3 o "2do al 70%", y La Agrícola Regional, textos de descuentos bancarios en el 100% de sus productos.
- **Cero no es "sin promociones".** Una cadena que no informó ninguna en todo el mes queda como "no informa", con el porcentaje vacío. En diciembre son 11 de las 20, entre ellas las de Changomás y Cencosud.

## Cobertura

| Código | KPI | Fórmula | Granularidad | Valor de la muestra |
|---|---|---|---|---|
| **K17** | Comercios que informaron | Comercios con datos actuales ese día / 12 esperados | Día | Faltó uno (La Agrícola Regional) el 6, 7 y 9 de diciembre |
| **K18** | Productos de la canasta con precio | Productos de la canasta con al menos un precio en la región / total de la canasta | Día × región | Entre 5.518 (Noreste) y 5.553 (Pampeana), de 5.553 (2 de diciembre) |

El Noreste tiene solo 44 sucursales de 6 comercios: sus números van a ser los más inestables.

## Cambios a este diccionario

Un KPI publicado no se redefine: si cambia la regla, se crea uno nuevo con otro código y se registra la decisión en [decisiones.md](decisiones.md). Los umbrales provisorios de la Fase 1 fueron la excepción: quedaron fijos en la Fase 2, antes de publicar ningún KPI.
