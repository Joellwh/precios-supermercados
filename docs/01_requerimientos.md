# Requerimientos de negocio

**Fase:** 1 · **Estado:** aprobado (2026-12-20), reglas ajustadas en la [Fase 2](02_calidad_datos.md) · **Diccionario de KPIs:** [kpi_diccionario.md](kpi_diccionario.md)

Este documento traduce las necesidades de tres equipos en preguntas, reglas y páginas de tablero con criterios de aceptación, y define cómo se calcula la inflación propia. Los equipos son ficticios; los datos son reales.

Salvo que se aclare, los números salen de los archivos de SEPA del 2 al 9 de diciembre de 2026 y usan solo los supermercados (R1), los productos con código de barras (EAN) y los precios mayores que cero. Los de la canasta son del 2 de diciembre. La Fase 2 sacó a Unicoop, que manda un archivo congelado: se corrigieron las reglas y los números de la canasta. Las mediciones de la sección 7 todavía lo incluyen, sin efecto práctico: es el 0,1% de las filas.

---

## 1. Contexto

El INDEC publica la inflación una vez por mes, a mediados del mes siguiente. Los supermercados informan sus precios a SEPA todos los días. El proyecto usa esos precios para medir la inflación de los productos de supermercado, compararla con la oficial y mirar lo que el IPC no muestra: qué cadena aumenta primero y cuánto cambia el precio de un mismo producto de una cadena a otra.

## 2. Alcance

**Incluido**
- Supermercados minoristas que informan a SEPA, en las seis regiones del IPC.
- Productos envasados con EAN que venden varias cadenas.
- Historia propia desde el 2026-12-02. La historia anterior es opcional (Fase 3b).

**Fuera de alcance**
- **La inflación general.** Un supermercado no vende alquileres, transporte ni educación.
- **Los productos frescos.** Cada cadena vende la carne, la fruta y la verdura con códigos propios. En una búsqueda por nombre, en la canasta comparable no apareció ninguno; solo versiones envasadas, como papas fritas o tomate en lata. Pesa mucho: en el GBA, carnes, pescados, frutas y verduras son el 47% de la división Alimentos y bebidas no alcohólicas del IPC.
- **Cantidades vendidas.** SEPA informa precios, no ventas.
- Descuentos por banco, tarjeta o programa de fidelidad.
- Mayoristas y pronósticos.

## 3. Stakeholders

| Equipo | Responsable (ficticio) | Qué decide con el tablero | Frecuencia |
|---|---|---|---|
| **Análisis económico** de una consultora | Economista jefe | Qué inflación de góndola anticipar antes del dato oficial | Semanal |
| **Compras** de una cadena | Gerente de precios | Dónde está cara o barata contra la competencia y cuándo mover precios | Diaria |
| **Periodismo de datos** de un medio | Editor de datos | Qué nota publicar, con un número que se pueda defender | Mensual |

## 4. Preguntas de negocio

| Código | Pregunta | KPIs |
|---|---|---|
| **E1** | ¿Cuánto aumentaron este mes los productos de supermercado? | K01, K02, K03 |
| **E2** | ¿Coincide con lo que mide el IPC para las mismas categorías? | K05, K06 |
| **E3** | ¿En qué regiones y categorías aumenta más? | K02, K04 |
| **E4** | ¿Los aumentos acompañan al dólar? | K02, K07 |
| **C1** | ¿Estamos caros o baratos contra las otras cadenas? | K08, K09 |
| **C2** | ¿Qué cadena aumenta primero y cuánto tardan las demás? | K13, K14 |
| **C3** | ¿Cada cuánto cambian los precios y de qué tamaño son los cambios? | K10, K11, K12 |
| **P1** | ¿Cuánto cambia el precio de un mismo producto según la cadena? | K08 |
| **P2** | ¿Qué cadena aumentó más en el mes? | K02 |
| **P3** | ¿Cuántos productos están en promoción y con cuánto descuento? | K15, K16 |

## 5. Reglas de negocio

| # | Regla | Definición |
|---|---|---|
| R1 | **Qué es un supermercado** | Todos los comercios de SEPA menos Farmacity (24), Axion (23), la estación de servicio (4) y Deheza (3). Deheza informa solo 255 productos, sobre todo golosinas, alfajores y jugos: es un quiosco, no un supermercado. Quedan 13 comercios, de los que 12 informan precios actuales: Unicoop (47) está congelado desde junio de 2025 ([D-011](decisiones.md#d-011--un-archivo-congelado-cuenta-como-no-informó)). |
| R2 | **Qué es una cadena** | La bandera, no la empresa: Jumbo, Disco y Vea son de Cencosud pero se muestran por separado. |
| R3 | **Qué producto es comparable** | El que tiene EAN y venden al menos 5 comercios con precios actuales en el mes. El 2 de diciembre eran 5.553 productos, que cubren el 44% de las filas; en todo el mes, hasta el 22, son 5.667. Los códigos que empiezan con 2 son internos de cada cadena y no cuentan como EAN. ([D-007](decisiones.md#d-007--canasta-y-categorías-con-reglas-sobre-la-descripción)) |
| R4 | **Qué precio se usa** | El de lista. Las promociones se miden aparte. ([D-006](decisiones.md#d-006--precio-de-lista-para-el-índice)) |
| R5 | **Región** | La que dan las coordenadas de la sucursal, no la provincia que declara. Las tiendas web quedan "Sin ubicar". ([D-009](decisiones.md#d-009--región-según-las-coordenadas-de-la-sucursal)) |
| R6 | **Fecha** | La de la carpeta de adentro del zip, no la de la descarga. |
| R7 | **Dato que falta** | Si un comercio no informó, o su archivo tiene más de 7 días, ese día queda sin dato: no se inventa un precio ni se da de baja nada. Un producto se da por discontinuado recién cuando falta 7 días seguidos. ([D-012](decisiones.md#d-012--un-precio-se-cierra-recién-a-los-7-días-de-ausencia)) |
| R8 | **Mes completo** | Un mes se publica si tiene al menos 20 días con datos. Un comercio entra en ese mes si informó al menos 15. ([D-013](decisiones.md#d-013--umbrales-fijados-antes-de-ver-el-índice)) |
| R9 | **Precios absurdos** | Se descartan los precios en cero o negativos, las variaciones mensuales a más del doble o a menos de la mitad y, al comparar cadenas, el precio que supera 3 veces la mediana de las demás o no llega a un tercio. ([D-013](decisiones.md#d-013--umbrales-fijados-antes-de-ver-el-índice)) |

## 6. Método del índice propio

La idea: comparar cada producto **consigo mismo, en la misma sucursal**, de un mes al otro, y promediar esas variaciones. La decisión completa está en [D-005](decisiones.md#d-005--índice-encadenado-con-media-geométrica-y-pesos-del-ipc).

1. **Precio del mes.** Para cada producto y sucursal, media geométrica de los precios de lista de los días con dato.
2. **Variación.** Precio del mes dividido por el del mes anterior, solo si el producto está en la misma sucursal los dos meses.
3. **Promedio por cadena.** Media geométrica de las sucursales de cada cadena en cada región. Así una cadena con muchas sucursales no decide sola el resultado: Día tiene 971 de las 2.589.
4. **Promedio por categoría.** Media geométrica de productos y cadenas, todos con el mismo peso, dentro de cada categoría del IPC y región.
5. **Encadenado.** El índice de cada mes es el anterior multiplicado por la variación. La base 100 es el primer mes.
6. **Total.** Las categorías se suman con los pesos que publica el INDEC para cada región, llevados a los precios del mes base. El total del país promedia las regiones según su parte del gasto ([D-018](decisiones.md#d-018--cómo-se-suman-categorías-regiones-y-cadenas)).

**Ejemplo con dos productos:** la yerba pasa de $4.000 a $4.400 (×1,10) y el arroz de $2.000 a $2.000 (×1,00). La variación es √(1,10 × 1,00) = 1,0488, o sea **+4,9%**. No importa que la yerba sea más cara: cuenta el cambio, no el precio.

**Altas, bajas y faltantes**

| Caso | Qué pasa |
|---|---|
| Producto nuevo | Entra cuando tiene dos meses seguidos. El primer mes no mide nada. |
| Producto que desaparece | Sale. No arrastra su último precio. |
| Falta algunos días | Se promedian los días que hay. |
| Cambia el tamaño del envase | Suele cambiar el EAN y entonces es un producto nuevo. **El índice no ve la reducción de envases.** |

### Contra qué se compara

Comparar con el IPC general sería tramposo, y con la división Alimentos también, por los frescos. La comparación es con las categorías del IPC que SEPA cubre, sumadas con los mismos pesos: el **IPC comparable** (K05). Salen de [`serie_ipc_aperturas.csv`](https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_aperturas.csv), que publica más detalle que el archivo por división y llega hasta noviembre de 2026.

| Código | Categoría del IPC | Comparación |
|---|---|---|
| 01.1.1 | Pan y cereales | Directa, sin el pan fresco |
| 01.1.4 | Leche, productos lácteos y huevos | Directa, sin los huevos frescos |
| 01.1.5 | Aceites, grasas y manteca | Directa |
| 01.1.8 | Azúcar, dulces, chocolate, golosinas | Directa |
| 01.2.1 | Café, té, yerba y cacao | Directa |
| 01.2.2 | Aguas, gaseosas y jugos | Directa |
| 02.1 | Bebidas alcohólicas | Directa |
| 05.6 | Conservación del hogar (limpieza) | Solo como referencia: el IPC incluye el servicio doméstico |
| 12.1 | Cuidado personal | Solo como referencia: el IPC incluye la peluquería |

Las dos últimas tienen índice propio, pero no entran en el IPC comparable. El archivo no trae el total nacional: se calcula con las seis regiones y los pesos del [Cuadro 6 de la metodología](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipc_nacional_2019.pdf).

### Qué no puede decir este índice

- No sabe qué se vende más: dentro de una categoría, un vino de nicho pesa igual que el más vendido.
- El INDEC releva supermercados **y** negocios de barrio; SEPA, solo cadenas.
- Una diferencia contra el IPC no prueba que alguno de los dos esté mal.

## 7. Qué se guarda y dónde

Medido con los 8 días, con cada opción guardada como tabla de DuckDB (la copia cruda, en Parquet y con todos los comercios). Las cuentas incluyen a Deheza, que no cambia el resultado: es el 0,05% de las filas.

| Opción | Tamaño | Por mes | Los 10 GB de MotherDuck duran |
|---|---|---|---|
| Copia cruda, todas las columnas | 117 MB por día | 3,5 GB | menos de 3 meses |
| Precio por sucursal, todos los días | 119 MB por día | 3,6 GB | menos de 3 meses |
| Promedio diario por cadena, región y producto | 17 MB por día | 0,5 GB | 19 meses |
| **Vigencias por sucursal: una fila solo cuando el precio cambia** | 119 MB al inicio y 4,2 MB por día | **0,13 GB** | **más de 6 años** |

Las vigencias funcionan porque los precios casi no se mueven: de un día al otro cambia el 1,65%. Y conservan el detalle que el promedio pierde: entre los productos que una cadena vende en varias sucursales de una región, uno de cada tres no tiene el mismo precio en todas.

**Decisión ([D-008](decisiones.md#d-008--vigencias-de-precios-en-la-nube-y-copia-cruda-en-disco)):** las vigencias van a MotherDuck para siempre. La Fase 2 volvió a medirlo y dio 0,11 GB por mes. La copia cruda se guarda en las releases del repo ([D-010](decisiones.md#d-010--copia-cruda-en-las-releases-del-repo)).

## 8. Páginas del tablero

| # | Página | Preguntas | Arriba | Centro | Abajo |
|---|---|---|---|---|---|
| 1 | **Resumen** | E1, E2, E4 | Inflación propia del mes, IPC comparable y brecha | Línea: índice propio, IPC comparable y dólar | Hasta qué día hay datos y qué cadenas faltan |
| 2 | **Categorías y regiones** | E2, E3 | Filtro de mes | Mapa de calor: categoría × región | Barras: propia contra IPC por categoría |
| 3 | **Cadenas** | C1, P1, P2 | Filtros de región y categoría | Barras: aumento del mes por cadena | Posición de precio de cada cadena y productos con más diferencia |
| 4 | **Quién aumenta primero** | C2, C3 | % diario de precios que cambian | Ranking: veces que cada cadena aumentó primero | Días que tardan las demás |
| 5 | **Promociones** | P3 | % de productos en promoción y descuento mediano | Línea diaria por cadena | Nota: qué cadenas no informan promociones |

## 9. Criterios de aceptación

**Generales**
- [ ] Cada pregunta se responde sin exportar datos.
- [ ] Los números coinciden con un cálculo independiente del mismo mes (Fase 5).
- [ ] Se ve hasta qué día hay datos y qué comercios faltan.
- [ ] Ninguna consulta supera las 150.000 filas, el límite del conector de Looker Studio.
- [ ] Toda comparación con el IPC aclara qué categorías incluye.

**Por página**
- [ ] **Resumen:** se entiende en 10 segundos y tiene como máximo 6 visuales.
- [ ] **Categorías y regiones:** limpieza y cuidado personal están marcadas como referencia.
- [ ] **Cadenas:** compara solo productos que venden las cadenas elegidas.
- [ ] **Quién aumenta primero:** muestra en cuántos casos se basa cada cadena.
- [ ] **Promociones:** distingue "sin promociones" de "no informa".

## 10. Supuestos y riesgos

- **La primera inflación mensual propia sale a fines de enero de 2027**, porque compara enero con diciembre. La interanual necesita un año, o la Fase 3b.
- **El precio de lista también puede traer ofertas.** En la muestra, el 83% de los cambios de La Anónima fueron bajas, casi todas del mismo día y con señales de ser ofertas ([Q16](02_calidad_datos.md#precios)). No se pueden separar: la Fase 5 mide cuánto mueven el índice.
- **Los pesos del IPC son de una encuesta de 2004/05.** Se usan igual: para comparar con el IPC hay que pesar como el IPC.
- **Los umbrales** (R8, R9 y los de K13) se fijaron en la Fase 2, antes de ver los resultados del índice, para no elegirlos a medida. Dos son un criterio y no una medición: el mínimo de 20 días y la ventana de 14.
