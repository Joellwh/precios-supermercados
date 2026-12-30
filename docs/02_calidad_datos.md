# Calidad de datos

**Fase:** 2 · **Análisis completo:** [notebooks/02_perfilado.ipynb](../notebooks/02_perfilado.ipynb) · **Funciones:** [src/conversion.py](../src/conversion.py) y [src/perfilado.py](../src/perfilado.py)

Este documento lista cada problema encontrado en los datos de SEPA, su tamaño y qué se decidió hacer. Los números salen del notebook, que se puede volver a ejecutar (salvo el tamaño en disco de las vigencias, medido aparte), y cubren 8 días seguidos: del 2 al 9 de diciembre de 2026.

## Resumen

**La base sirve para medir inflación.** Se leyeron todas las filas, la clave (comercio, bandera, sucursal y EAN) no se repite nunca y las sucursales conservan su id. El mismo código de barras es el mismo producto en todas las cadenas: fuera de Cencosud, que carga mal las unidades, el contenido del envase coincide en más del 95% de los casos.

Los problemas que podían arruinar los resultados son tres:

1. **Un supermercado congelado.** Unicoop manda todos los días el mismo archivo de junio de 2025. Con esos precios viejos, la diferencia típica entre la cadena más cara y la más barata daba 32%; sin ellos, da 18%.
2. **Días parciales.** Hay cadenas que informan, pero les faltan sucursales o productos enteros. Leído sin cuidado, parece que dejaron de vender cientos de miles de productos.
3. **Ofertas cargadas como precio de lista.** El 3 de diciembre, La Anónima bajó 158.000 precios de un día para el otro.

## Cómo se clasifica cada problema

| Gravedad | Qué significa | Qué hace la carga |
|---|---|---|
| 🔴 **Crítica** | Si no se trata, los KPIs dan mal | Lo excluye o lo corrige con una regla, y un test avisa si aparece un caso nuevo |
| 🟡 **Advertencia** | Afecta a pocas filas o a algo secundario | Lo marca, cuenta cuántas filas son y sigue |
| ⚪ **Informativa** | Es una característica de los datos | Nada; queda documentada |

---

## Catálogo de problemas

### Archivos y días

| Código | Problema | Tamaño | Gravedad | Decisión |
|---|---|---|---|---|
| **Q01** | **Unicoop (47) está congelado.** El pie de su archivo dice 11 de junio de 2025 todos los días. En el 37% de los productos de la canasta era el más barato, solo por tener precios viejos. | 1 comercio, 3 sucursales, 19.272 filas por día | 🔴 | Un archivo generado más de 7 días antes de la entrega cuenta como "no informó" ([D-011](decisiones.md#d-011--un-archivo-congelado-cuenta-como-no-informó)). Si Unicoop vuelve a actualizar, entra solo. |
| **Q02** | Comercios que algunos días no informan. | La Agrícola Regional, 3 de 8 días. También Farmacity, que no se usa. Después de este perfilado faltó Coto, el 20 y el 21/12. | 🔴 | Regla R7: es un día sin dato, no una baja. |
| **Q04** | **Días parciales.** Cooperativa Obrera informó sin 60 de sus sucursales el 6/12 y sin 38 el 8/12. A Día le faltaron 444 productos en todas sus sucursales el 8/12, y volvieron al día siguiente. Cencosud informó solo 1.008 precios el 25/12, con la lista de sucursales vacía, y el 26 volvió a la normalidad. | 434.000 precios de Día en un solo día | 🔴 | Un precio sigue vigente hasta que el producto falta 7 días seguidos ([D-012](decisiones.md#d-012--un-precio-se-cierra-recién-a-los-7-días-de-ausencia)). |
| **Q05** | Productos que faltan unos días y vuelven, sin que falte el comercio ni la sucursal. | 98.647 ausencias, sin contar a los comercios de Q02 y Q04 | 🟡 | La misma regla de los 7 días. |
| **Q03** | Comodín parte 25 sucursales en dos líneas. Además, cada archivo termina con líneas en blanco y un pie que no es un dato. | 25 filas por día | 🟡 | La conversión une las filas cortadas y saltea el resto. Si una línea de productos no se puede leer, la cuenta: en 8 días no hubo ninguna. |

### Sucursales

| Código | Problema | Tamaño | Gravedad | Decisión |
|---|---|---|---|---|
| **Q06** | Sucursales con precios que no están en el listado de sucursales: no se sabe dónde quedan. | 9 sucursales. El 2/12 sumaban 56.489 precios (0,4%), casi todos de 2 sucursales de Changomás. | 🟡 | Quedan con región "Sin ubicar": cuentan para la cadena, no para las regiones. |
| **Q07** | Sucursales del listado que nunca informaron un precio utilizable. | 35 (30 de Carrefour) | ⚪ | No aportan filas. No se cuentan como sucursales activas. |
| **Q08** | Sin provincia (36), provincia mal escrita (1) o coordenadas fuera del país (1). | 38 | 🟡 | La región sale de las coordenadas ([D-009](decisiones.md#d-009--región-según-las-coordenadas-de-la-sucursal)). La que tiene la longitud sin el signo menos se corrige a mano. |

### Productos

| Código | Problema | Tamaño | Gravedad | Decisión |
|---|---|---|---|---|
| **Q09** | **Códigos internos marcados como EAN.** Los que empiezan con 2 son de uso interno de cada negocio (carne, verdura, rotisería): el mismo número puede ser otra cosa en otra cadena. | 1.729 códigos, 243.221 filas el 2/12 | 🟡 | No cuentan como EAN. Ninguno llegó a la canasta, pero nada impide que pase. |
| **Q10** | Descripciones o contenidos que cambian. | 46 descripciones y 29 contenidos en una semana, sobre 124.889 productos | ⚪ | El snapshot de dbt guarda la historia (Fase 4). La categoría se asigna por EAN, no por la descripción del día. |
| **Q11** | La unidad de medida está escrita de 58 formas distintas (`GR`, `gr.`, `grm`, `KGM`, `cmq`…). | Todos los comercios | ⚪ | Catálogo de equivalencias en [unidades.csv](../dbt/seeds/unidades.csv). |
| **Q12** | **Contenido mal cargado.** Cencosud informa kilos o litros con la etiqueta de gramos o mililitros. Carrefour y California ponen todo como "unidad". | 1.759 de los 3.724 productos de Cencosud que se pueden comparar | ⚪ | Ningún KPI usa el contenido: se compara por EAN. No se puede publicar un precio por kilo sin arreglarlo antes. |

### Precios

| Código | Problema | Tamaño | Gravedad | Decisión |
|---|---|---|---|---|
| **Q13** | Precios en cero. | 70 por día, siempre de California | 🟡 | Se descartan (R9). |
| **Q14** | Precios de relleno: menús de rotisería a $0,10, electrodomésticos a $99.999 o $999.999. | 102 productos, ninguno en la canasta | ⚪ | No entran al índice porque no están en la canasta. |
| **Q15** | Precios viejos sueltos, como una Coca-Cola de 1,5 litros a $183 cuando las demás cadenas cobran unos $4.400. | 13 de 33.979 precios de la canasta | 🟡 | Se descarta el precio de una cadena que supera 3 veces la mediana de las demás o no llega a un tercio (R9). |
| **Q16** | **Ofertas cargadas como precio de lista.** El 3/12 La Anónima bajó precios en todas sus sucursales, sin informar una promoción para la mayoría. 50.855 quedaron con centavos, y en el 63% de esos el precio por tres da un número redondo: parecen ofertas "llevando 3". | 157.831 precios, el 16% de la cadena | 🟡 | No hay forma segura de separarlas, así que no se corrigen. La Fase 5 calcula el índice con y sin La Anónima, y publica la diferencia. |
| **Q17** | **Subas que se deshacen.** En Día, el 29% de las subas baja antes de los 3 días; en Coto, el 9%; en las otras cadenas grandes, cerca del 1% o menos. | 24% de los cambios de Día vuelve al precio anterior en la semana | 🔴 para K13 | Para el liderazgo en aumentos, una suba cuenta solo si se mantiene 3 días. |

### Promociones

| Código | Problema | Tamaño | Gravedad | Decisión |
|---|---|---|---|---|
| **Q18** | Cadenas que no informan promociones: California, Comodín, Mariano Max, Cencosud y Changomás. La Agrícola Regional pone un descuento bancario en `promo2` en todas sus filas. | 6 de 12 comercios sin `promo1` | 🟡 | El tablero muestra "no informa", no cero. `promo2` no se usa. |
| **Q19** | `promo1` igual o mayor que el precio de lista. | 14 filas el 2/12, todas de Carrefour | ⚪ | La fórmula de K15 ya las descarta. |
| **Q20** | El porcentaje en promoción salta: Día pasó de 8,1% a 19,8% de un día al otro, y volvió a 8,5% el 9/12. El salto se repitió los tres jueves (3, 10 y 17), y los tres miércoles estuvo en 9%. | — | ⚪ | K15 se muestra como serie diaria. Un solo día engaña. |

---

## Cuánto se mueven los precios

De un día al otro cambia el **1,65%** de los precios, entre 0,34% y 4,09% según el día. El 60% de los cambios son subas. La suba mediana es de 5,6% y la baja mediana, de 4,4%.

Eso confirma el diseño de guardar vigencias (D-008): en 7 días aparecieron 2,19 millones de filas nuevas contra 14,5 millones iniciales. Guardadas en DuckDB ocupan 26 MB, o sea unos 3,7 MB por día y **0,11 GB por mes**, un poco menos que los 0,13 GB estimados en la Fase 1.

---

## Umbrales definitivos

Se fijaron **antes de calcular el índice**, para no elegirlos según el resultado ([D-013](decisiones.md#d-013--umbrales-fijados-antes-de-ver-el-índice)).

| Umbral | Valor | En qué se basa |
|---|---|---|
| Mes completo (R8) | 20 días con datos | Criterio, no medición: son dos tercios del mes. Con 8 días de muestra no se puede probar. |
| Comercio dentro del mes (R8) | 15 días con datos | Deja entrar a La Agrícola Regional, que informó 5 de 8 días: a ese ritmo, unos 19 por mes. |
| Archivo congelado (R7) | Más de 7 días de atraso | Todos los demás tienen 0 o 1 día de atraso; Unicoop, más de 500. |
| Producto que ya no se vende (R7) | 7 días seguidos sin aparecer | Las ausencias cortas son las más comunes: 1 día es el caso más frecuente. |
| Variación mensual absurda (R9) | Más del doble o menos de la mitad | En la canasta, solo 208 de 1.011.823 cambios diarios la superan. |
| Precio absurdo contra las demás cadenas (R9) | Más de 3 veces la mediana, o menos de un tercio | Son 13 de 33.979. El 98% está entre 0,70 y 1,24 veces la mediana. |
| Suba mínima (K13) | 1% | Solo el 1,5% de los cambios de la canasta son subas más chicas. |
| Suba que se mantiene (K13) | 3 días | Q17. |
| Cadenas por episodio (K13) | 3 comercios | En una semana, 904 productos ya subieron en 3 o más comercios. |
| Ventana del episodio (K13) | 14 días | Criterio, no medición: la muestra es más corta que la ventana. |

---

## Tests de dbt que salen de acá

Se escriben en las Fases 4 y 5.

| Test | Qué verifica | Origen | Si falla |
|---|---|---|---|
| T01 | Clave única: fecha, comercio, bandera, sucursal y EAN | Sección 3 del notebook | Error |
| T02 | Ninguna línea de productos sin leer | Q03 | Error |
| T03 | El archivo de cada comercio tiene como mucho 7 días | Q01 | Aviso |
| T04 | Informaron los 12 comercios esperados | Q02 | Aviso |
| T05 | Cada comercio trae al menos el 95% de sus filas y sucursales del día anterior | Q04 | Aviso |
| T06 | Precio de lista mayor que cero en los modelos | Q13 | Error |
| T07 | Ningún código interno (prefijo 2) en la canasta | Q09 | Error |
| T08 | Toda sucursal con precios tiene región o figura como "Sin ubicar" | Q06, Q08 | Error |
| T09 | Toda unidad de medida está en el catálogo | Q11 | Aviso |
| T10 | Menos del 10% de los precios de un comercio cambia en un día | Q16 | Aviso |
| T11 | Ninguna variación mensual fuera de los límites en el índice | R9 | Error |
| T12 | Las vigencias de un mismo precio no se superponen | Q04, Q05 | Error |

## Qué no se pudo ver con 8 días

- **Ausencias de más de 6 días.** El umbral de 7 se revisa cuando haya un mes completo.
- **Cuánto duran las ofertas de La Anónima.** Las rebajas del 3/12 seguían vigentes el 9/12.
- **Si hay un patrón por día de la semana.** Hubo más cambios de miércoles a viernes, pero una sola semana no alcanza para afirmarlo.
