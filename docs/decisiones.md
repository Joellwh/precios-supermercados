# Registro de decisiones

Cada decisión importante del proyecto: qué se eligió, por qué, cuánto cuesta y qué se descartó. Las más nuevas van abajo.

---

## D-001 · BigQuery con cuenta de facturación, no en modo sandbox

**Fecha:** 2026-12-09 · **Fase:** 0 · **Estado:** reemplazada por D-004

**Decisión:** usar la capa gratuita de BigQuery con una cuenta de facturación asociada, en la ubicación `US`.

**Por qué:** el [sandbox](https://cloud.google.com/bigquery/docs/sandbox) no pide tarjeta, pero no admite sentencias DML (`MERGE`, `INSERT`, `DELETE`), que son las que usan los modelos incrementales y los snapshots de dbt. Además, sus tablas vencen a los 60 días y sus 10 GB son de por vida: borrar datos no devuelve espacio. La ubicación es `US` porque la [capa gratuita de Cloud Storage](https://cloud.google.com/free/docs/free-cloud-features) solo vale en regiones de ese país.

**Costo:** pide una tarjeta. Es gratis hasta 10 GB guardados y 1 TB consultado por mes; lo que se pase, se cobra. Tres controles:
- una cuota diaria de consultas, que sí corta;
- `maximum_bytes_billed` en dbt, que rechaza cualquier consulta de más de 5 GB;
- un presupuesto con alertas, que avisa pero **no** corta.

Ninguno limita el almacenamiento: eso depende del grano que se elija en la Fase 1.

**Descartada:** *sandbox*, por lo anterior.

---

## D-002 · dbt 1.12 hasta empezar a modelar

**Fecha:** 2026-12-09 · **Fase:** 0 · **Estado:** reevaluada en D-017: sigue la 1.12

**Decisión:** usar dbt Core 1.12 con el adaptador `dbt-bigquery`, y volver a evaluar dbt 2 al comienzo de la Fase 4.

**Por qué:** dbt 2 ya es la versión que se instala por defecto, pero la 1.x [sigue con soporte completo](https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade/upgrading-to-v2) y falta comprobar que la integración con Dagster (Fase 6b) ande bien con la 2. Hoy no hay ningún modelo escrito, así que cambiar más adelante no cuesta nada.

**Costo:** las funciones nuevas van a salir solo en la 2.

---

## D-003 · En la PC, credencial de la sesión y no una clave en un archivo

**Fecha:** 2026-12-09 · **Fase:** 0 · **Estado:** reemplazada por D-004

**Decisión:** dbt se conecta con la sesión de Google de quien lo corre (`gcloud auth application-default login`). La cuenta de servicio para GitHub Actions se crea recién cuando un flujo la necesite (Fase 3).

**Por qué:** una clave en un archivo no vence y puede terminar publicada por error. Crear hoy una que nadie usa es riesgo sin beneficio.

**Costo:** hay que instalar Google Cloud CLI.

---

## D-004 · DuckDB y MotherDuck en lugar de BigQuery

**Fecha:** 2026-12-15 · **Fase:** 0

**Decisión:** transformar con dbt sobre DuckDB (local y en GitHub Actions) y publicar las tablas finales en MotherDuck, en su plan gratuito Lite, sin tarjeta. Reemplaza a D-001 y D-003.

**Por qué:** la capa gratuita de BigQuery exige una cuenta de facturación con tarjeta. Ningún control corta el almacenamiento, y en un proyecto personal un cobro en dólares es un riesgo que no vale la pena. Además:
- DuckDB es gratis y no tiene límites. Lee zips, CSV y Parquet directo, y el disco local alcanza para años de historia cruda.
- El [plan Lite de MotherDuck](https://motherduck.com/product/pricing/) no pide tarjeta e incluye 10 GB guardados y 10 horas de cómputo por mes, con un tope de [20 minutos de CPU por día](https://motherduck.com/docs/about-motherduck/billing/managing-billing/). Sin tarjeta, no hay forma de cobrar.
- Looker Studio se conecta a MotherDuck con su conector de PostgreSQL, que es gratis ([documentación](https://motherduck.com/docs/integrations/bi-tools/looker/data-studio/)).
- dbt funciona igual (`dbt-duckdb`): modelos, tests, incrementales y snapshots. Lo aprendido se lleva a cualquier otro motor.

**Costo:** BigQuery no figura en el proyecto, aunque aparece mucho en las búsquedas laborales. MotherDuck guarda solo lo que hace falta publicar, no la historia cruda completa. Si un día se pasan los límites del plan gratuito, el servicio se frena.

**Descartadas:**
- *BigQuery con la prueba gratuita:* dura 90 días; después hay que pasar a una cuenta paga o el proyecto se apaga.
- *BigQuery sandbox:* sin tarjeta, pero las tablas vencen a los 60 días y no admite los incrementales (D-001).
- *Postgres gratuito en la nube (Neon, Supabase):* medio GB, poco para esta escala.

---

## D-005 · Índice encadenado con media geométrica y pesos del IPC

**Fecha:** 2026-12-20 · **Fase:** 1

**Decisión:** comparar cada producto consigo mismo en la misma sucursal, mes contra mes; promediar las variaciones con media geométrica (índice de Jevons) dentro de cada categoría del IPC y región; encadenar los meses, y sumar las categorías con los pesos del INDEC. El detalle está en los [requerimientos](01_requerimientos.md#6-método-del-índice-propio).

**Por qué:**
- SEPA no informa ventas, así que no hay con qué pesar cada producto. La media geométrica sin pesos es lo habitual en ese caso, y el INDEC también la usa para promediar los precios de una misma variedad ([metodología del IPC](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipc_nacional_2019.pdf), sección 5).
- Comparar solo productos presentes los dos meses evita que una alta o una baja se lea como inflación.
- Con los mismos pesos que el IPC, la brecha no se debe a que cada índice pese distinto las categorías.

**Costo:** un producto que se vende poco pesa igual que uno que se vende mucho, y no se detecta la reducción de envases.

**Descartadas:**
- *Promedio simple de precios:* sube si una cadena agrega productos caros, aunque nada aumente.
- *Media aritmética de las variaciones:* con dos productos, si uno se duplica y después vuelve a su precio y el otro no cambia, al encadenar da +12,5% en lugar de 0%.
- *Canasta fija:* se achica todos los meses, porque los productos se discontinúan.

---

## D-006 · Precio de lista para el índice

**Fecha:** 2026-12-20 · **Fase:** 1

**Decisión:** el índice usa el precio de lista. Las promociones tienen KPIs propios (K15 y K16).

**Por qué:** las cadenas no informan las promociones igual. El 2 de diciembre, Día las informó en el 8,1% de sus filas y Cooperativa Obrera en el 8,6%; Changomás y Cencosud, en ninguna. Con el precio promocional, la diferencia entre cadenas mediría quién carga mejor el archivo.

**Costo:** si una cadena sube el precio de lista y lo compensa con promociones, el índice muestra un aumento que el cliente no paga.

**Descartada:** *el menor entre lista y promoción*, por lo anterior y porque algunas exigen comprar varias unidades o pagar con cierto banco.

---

## D-007 · Canasta y categorías con reglas sobre la descripción

**Fecha:** 2026-12-20 · **Fase:** 1

**Decisión:** la canasta son los EAN que venden al menos 5 comercios (6.057 el 2 de diciembre; 5.553 sin Unicoop, D-011). Cada uno se asigna a una categoría del IPC con una tabla de reglas sobre la descripción ("YERBA" → 01.2.1). Lo que ninguna regla reconoce queda "sin clasificar" y fuera del índice. Se revisa a mano una muestra y se publica el porcentaje de aciertos.

**Por qué:** SEPA no trae categoría. La descripción suele empezar con el tipo de producto: las 300 primeras palabras más comunes cubren el 90% de la canasta. Una tabla de reglas se puede leer, corregir y testear con dbt.

**Costo:** hay que escribir y mantener unas 300 reglas, y palabras como "CREMA" son ambiguas (¿de leche o para manos?) y necesitan una segunda palabra.

**Descartadas:**
- *Todos los EAN compartidos por 2 comercios o más:* son 21.061, más del triple de trabajo.
- *Un modelo de lenguaje que clasifique:* cuesta dinero y es más difícil explicar por qué un producto quedó en una categoría.

**Al construirlo (2026-12-24, Fase 4):**
- **La canasta se cuenta por mes, no por día.** El 22 de diciembre faltaron Coto y La Agrícola, y los productos con 5 comercios bajaron de 5.511 (el 19) a 3.736. Contando todo diciembre hasta el 22 son 5.667.
- **Votan las descripciones.** Cada comercio describe el producto a su manera, a veces con abreviaturas ("PVO POSTR CHOCO LIGH"). Se clasifica cada descripción y gana la categoría más votada. Un empate queda sin clasificar.
- **Dentro de una descripción, manda lo que aparece primero:** "GALLETITAS CHOCOLATE" es galletita. Si dos reglas empiezan en el mismo lugar, gana la que abarca más texto: "CREMA CHANTILLY" le gana a "CREMA".
- **Fueron 1.043 reglas, no 300,** por las abreviaturas y las marcas.
- **Los casos dudosos siguen la COICOP,** la clasificación internacional en la que se basa el IPC, porque el INDEC no publica una lista producto por producto. Por ejemplo, los alfajores y las obleas van con pan y cereales; los helados y los endulzantes, con azúcar y golosinas; las salsas y la sal quedan fuera de la comparación.
- **Aciertos: 198 de 200** en una muestra al azar ([detalle](03_modelo.md#productos-por-categoría)).

---

## D-008 · Vigencias de precios en la nube y copia cruda en disco

**Fecha:** 2026-12-20 · **Fase:** 1 · **Estado:** dónde va la copia cruda, reemplazado por D-010

**Decisión:** en MotherDuck se guarda una fila por cada período en que un precio no cambió (producto, sucursal, precio, desde, hasta). La copia cruda de cada día, en Parquet, queda en el disco de la PC.

**Por qué:** de un día al otro cambia el 1,65% de los precios. Repetir los otros gasta 3,6 GB por mes; las vigencias, unos 0,13 GB, sin perder detalle ([mediciones](01_requerimientos.md#7-qué-se-guarda-y-dónde)).

**Costo:** la carga es más compleja. Hay que cerrar una vigencia cuando el producto desaparece, pero no cuando el comercio no informó ese día. Y los días se tienen que cargar en orden: corregir uno viejo obliga a rehacer los siguientes.

**A resolver en la Fase 3:** la descarga corre en GitHub Actions y la copia cruda tiene que llegar a la PC. Una opción son los archivos adjuntos de cada ejecución (*artifacts*), que [duran hasta 90 días](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization). Falta confirmar cuánto espacio permite GitHub sin pagar.

**Descartadas:**
- *Todos los días completos en la nube:* llena los 10 GB en menos de 3 meses.
- *Solo el promedio por cadena y región:* ocupa cuatro veces más que las vigencias y pierde las sucursales.

---

## D-009 · Región según las coordenadas de la sucursal

**Fecha:** 2026-12-20 · **Fase:** 1

**Decisión:** la región sale de las coordenadas, con la [API Georef](https://apis.datos.gob.ar/georef/api/) del Estado, que devuelve provincia y partido. Ciudad de Buenos Aires y los 24 partidos del conurbano son GBA; el resto de la provincia es Pampeana. El resultado se guarda en una tabla y solo se consulta la API por sucursales nuevas.

**Por qué:** la provincia que declaran las cadenas no alcanza para separar el GBA, y además tiene errores. De 2.633 sucursales, 36 no la informan, una dice "Buenos Aires" en lugar del código y 50 tienen un código que no coincide con las coordenadas. En 23 casos Carrefour usó `AR-C` (Ciudad de Buenos Aires) para sucursales de Córdoba, que es `AR-X`.

**Costo:** depende de que las coordenadas estén bien. En la prueba del 2026-12-20, Georef ubicó todas menos una, que tiene la longitud sin el signo menos. Las que no se puedan ubicar se corrigen a mano.

**Al construirlo (2026-12-24, Fase 4):**
- **El signo se corrige solo.** Toda la Argentina tiene latitud y longitud negativas, así que se fuerza el signo. Con eso, Georef ubicó las 3.030 coordenadas y no hizo falta corregir ninguna a mano.
- **Las tiendas web quedan "Sin ubicar".** Venden en varias regiones y su dirección no dice en cuál. Son 3: dos de La Anónima y una de Día. Con su dirección, La Anónima figuraría en el GBA, donde no tiene ninguna sucursal física.
- **Queda una dudosa:** un Carrefour Express (San Juan 1128) con localidad "Córdoba" y coordenadas de Mendoza. Se respetan las coordenadas.

**Descartada:** *usar la localidad:* es texto libre y cada cadena la escribe distinto.

---

## D-010 · Copia cruda en las releases del repo

**Fecha:** 2026-12-21 · **Fase:** 2

**Decisión:** el workflow [descarga diaria](../.github/workflows/descarga-diaria.yml) corre todos los días en GitHub Actions, baja los zips que falten y sube cada uno, tal como lo publica el portal, a una release del repo por mes (`sepa-2026-12`, con `sepa_2026-12-15.zip` y los demás). Reemplaza la parte de D-008 que guardaba la copia cruda solo en la PC.

**Por qué:**
- La descarga desde GitHub anda: el 2026-12-21 bajó y controló un zip completo en menos de medio minuto. Desde la PC, el 9 de diciembre se cortaron 17 intentos.
- Los archivos de una release pueden pesar hasta 2 GB cada uno y [no hay límite total](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases). Los adjuntos de cada ejecución (*artifacts*) no sirven: la cuenta gratuita tiene 500 MB en total y un zip pesa unos 330 MB.
- La licencia de SEPA ([Creative Commons Atribución 4.0](https://datos.produccion.gob.ar/dataset/sepa-precios)) permite redistribuir los datos citando la fuente. Cada release la cita.
- Cualquiera, incluida la PC, puede bajar un día desde un link fijo, sin token.
- El zip original, sin convertir, es la copia más fiel, y se puede volver a controlar con su CRC.

**Costo:** unos 330 MB por día, 120 GB por año, públicos y a nombre del repo. Si GitHub limitara el espacio, habría que mudar la historia.

**Descartadas:**
- *Adjuntos de cada ejecución:* 500 MB en total y vencen a los 90 días.
- *Solo la PC:* la conexión corrompe descargas y la PC no siempre está prendida.
- *Convertir a Parquet antes de guardar:* ocupa un tercio, pero deja de ser el original y cualquier error de la conversión se perdería para siempre.

---

## D-011 · Un archivo congelado cuenta como "no informó"

**Fecha:** 2026-12-22 · **Fase:** 2

**Decisión:** si la fecha que figura al pie del archivo de un comercio tiene más de 7 días de atraso, ese comercio se trata como si ese día no hubiera informado. Hoy es el caso de Unicoop, que repite todos los días el archivo del 11 de junio de 2025. Quedan 12 comercios activos y la canasta pasa de 6.057 a 5.553 productos.

**Por qué:** sus precios de hace un año y medio parecen una cadena baratísima. Era la más barata en el 37% de los productos de la canasta, y llevaba la diferencia típica entre cadenas de 18% a 32%. En el índice habría sumado una cadena con inflación cero.

**Costo:** 504 productos dejan de llegar a los 5 comercios y salen de la canasta.

**Descartadas:**
- *Sacar a Unicoop por su número, como a Farmacity:* no detecta al próximo que se congele, ni lo deja volver si se actualiza.
- *Mirar si los precios no cambian:* California pasó 4 días seguidos sin cambiar ninguno y su archivo es del día.

---

## D-012 · Un precio se cierra recién a los 7 días de ausencia

**Fecha:** 2026-12-22 · **Fase:** 2

**Decisión:** la vigencia de un precio (D-008) se cierra cuando cambia, o cuando el producto falta 7 días seguidos en una sucursal. Si vuelve antes con el mismo precio, sigue la misma vigencia. Los días que faltó se guardan como días sin dato.

**Por qué:** en 8 días hubo más de un millón de ausencias que terminaron con el producto de vuelta, la mayoría por días parciales de Día y Cooperativa Obrera. Cerrar y volver a abrir cada una llenaría la tabla de altas y bajas falsas.

**Costo:** un producto que se discontinúa aparece como vigente hasta 7 días de más. El índice no se entera, porque promedia solo los días con dato.

**Descartada:** *marcar solo los días parciales y cerrar todo lo demás:* también hay casi 100.000 ausencias cortas en comercios que esos días informaron bien.

---

## D-013 · Umbrales fijados antes de ver el índice

**Fecha:** 2026-12-22 · **Fase:** 2

**Decisión:** los umbrales de R7, R8, R9 y K13 quedan fijos con los valores de [calidad de datos](02_calidad_datos.md#umbrales-definitivos). Desde acá, cambiar uno exige una decisión nueva que muestre el índice con el valor viejo y con el nuevo.

**Por qué:** si se eligieran mirando el índice, sería fácil quedarse, aun sin querer, con los que lo acercan al IPC.

**Costo:** el mínimo de 20 días y la ventana de 14 son un criterio razonable y no una medición: la muestra tiene 8 días.

**Descartada:** *esperar a tener un mes de datos:* para entonces ya se podría calcular el primer índice.

---

## D-014 · Los datos crudos quedan en Parquet y DuckDB los lee con vistas

**Fecha:** 2026-12-22 · **Fase:** 3

**Decisión:** cada día se convierte en tres archivos Parquet, que se reemplazan enteros si el día se vuelve a cargar. DuckDB no copia esos datos: los lee con vistas y guarda solo la tabla de control, `crudo.cargas`.

**Por qué:** el plan era copiar cada día a una tabla con borrar e insertar por fecha. Medido con el 2 de diciembre, un día ocupa 398 MB como tabla y 118 MB en Parquet. Además, repetir un día dejó el archivo de DuckDB 400 MB más grande, porque el espacio borrado no se devuelve al disco. Reemplazar archivos da el mismo resultado (un día repetido no se duplica) y ocupa menos de un tercio.

**Costo:** las vistas guardan la ruta de la carpeta: si se mueve, hay que volver a correr la carga. Y la base sola no alcanza, hacen falta también los Parquet.

**Descartada:** *tabla con borrar e insertar por fecha:* unos 145 GB por año, además de los Parquet. Esa estrategia se usa en los modelos de dbt (Fase 4), que guardan muchas menos filas.

## D-015 · El dólar se baja a mano, una vez por mes

**Fecha:** 2026-12-22 · **Fase:** 3

**Decisión:** la serie del dólar mayorista se guarda desde el navegador una vez por mes, y `src/dolar.py` controla el archivo y lo carga.

**Por qué:** el BCRA responde con error 403 a las consultas hechas desde Python. El dólar se usa en un solo indicador (K07), que es mensual, así que un paso manual por mes alcanza.

**Costo:** es el único dato que no se actualiza solo. Si nadie lo baja, a K07 le falta el último mes.

**Descartadas:**
- *Cambiar el nombre con el que se presenta el programa:* funciona, pero es esquivar un bloqueo que puso el sitio.
- *Sacar el dólar del alcance:* se pierde la pregunta E4, si los aumentos acompañan al dólar.

## D-016 · Las vigencias incluyen la promoción y se arman en Python

**Fecha:** 2026-12-22 · **Fase:** 3

**Decisión:** `src/publicacion.py` compara cada día con las vigencias que ya están en MotherDuck y sube solo lo que cambió. Una vigencia se corta cuando cambia el precio de lista **o** el de promoción. dbt parte de esa tabla.

**Por qué:**
- K15 y K16 necesitan las promociones de cada día, y el día completo no entra en la nube (D-008). Guardarlas en la misma fila evita una segunda tabla.
- GitHub Actions empieza cada día con una máquina vacía. Lo único que sobrevive es lo publicado, así que la comparación tiene que salir de ahí.
- La comparación se hace en la máquina que publica, para gastar poco del cómputo gratuito de MotherDuck.

**Costo:** con la promoción se abren más filas: en una muestra de 1 de cada 10 EAN, los cambios pasan de 167.000 a 297.000 en una semana. Los 8 días ocupan 183 MB en un archivo de DuckDB. La lógica de las vigencias queda en Python, con sus propios tests, y no en dbt.

**Descartadas:**
- *Un snapshot de dbt:* necesita el día completo cargado en la nube, y cerraría una vigencia por cada ausencia corta.
- *Actualizar la última fecha de cada precio todos los días:* reescribe 14 millones de filas para no decir nada nuevo.

---

## D-017 · dbt 1.12 calcula en la máquina y publica solo los marts

**Fecha:** 2026-12-24 · **Fase:** 4

**Decisión:** seguir con dbt Core 1.12. Lee las vigencias de MotherDuck, calcula en un archivo local y escribe en la nube solo las tablas finales, en el esquema `marts`.

**Por qué no dbt 2:** se probó la 2.0.20 en un entorno aparte. Modelos, tests y la conexión a MotherDuck andan, pero su driver trae DuckDB 1.5.4 y no puede abrir los archivos que crea el resto del proyecto con la 2.0.1. Además, ese driver se baja de internet en la primera ejecución: la primera vez llegó dañado. La 1.12 [sigue con soporte completo](https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade/upgrading-to-v2).

**Por qué no calcular en MotherDuck:** el plan gratuito da 20 minutos de CPU por día para toda la cuenta, y ahí también tienen que entrar la publicación y el tablero. Desde la PC, el paso más pesado hasta ahora (24 millones de vigencias) tarda 7 segundos sobre una copia local.

**Costo:** cada ejecución baja todas las vigencias; desde la PC, unos 3 minutos. Va a crecer con la historia.

**Cuándo revisarlo:** cuando el driver de dbt 2 use la misma versión de DuckDB que el proyecto, o si bajar las vigencias deja de ser razonable.

---

## D-018 · Cómo se suman categorías, regiones y cadenas

**Fecha:** 2026-12-25 · **Fase:** 4

**Decisión:** completa a D-005 en lo que el método no decía.
- **El total del país** promedia las regiones según su parte del gasto (cuadro 6 de la [metodología del IPC](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipc_nacional_2019.pdf)), también para cada categoría.
- **Todas las cadenas usan los mismos pesos** por categoría: los del INDEC (cuadro 7), llevados al mes base con el IPC y después con el índice propio de todas las cadenas.
- **Una cadena en todo el país** promedia todas sus sucursales, sin pesar por región e incluyendo las que no se pudieron ubicar.
- **Un producto cuenta** si estuvo en la canasta los dos meses que se comparan.
- **Si a una serie le falta un mes,** su índice queda vacío desde ahí, pero su variación mensual vuelve cuando hay dos meses seguidos.

**Por qué:**
- La fórmula del país se eligió probándola contra los datos del INDEC, de 2016 a noviembre de 2026: reproduce el nivel general y las divisiones 01, 02, 05 y 12 con una diferencia máxima de 0,05%. Pesar además por categoría se aparta hasta 0,4%.
- Con los mismos pesos, la diferencia entre dos cadenas sale de sus precios y no de qué vende cada una.
- Encadenar un mes que falta como si nada hubiera cambiado sería inventar un dato (R7).

**Costo:** si una cadena no vende una categoría, su total reparte ese peso entre las demás. Y el total necesita el IPC del mes base: el de diciembre sale a mediados de enero.

**Descartada:** *completar el mes que falta con la variación de las otras cadenas,* como hace el INDEC con los precios que no consigue. Se puede agregar si pasa seguido.

---

## D-019 · Las diferencias entre cadenas se miden por mes

**Fecha:** 2026-12-25 · **Fase:** 4

**Decisión:** K08 usa el precio del mes de cada sucursal, el mismo del índice, y no el de cada día como decía el diccionario.

**Por qué:** da casi lo mismo y cuesta mucho menos. En todo el país, el producto típico cuesta 1,25 veces más en la cadena más cara el 5 de diciembre, 1,26 el 19 y 1,24 con el precio del mes. Por día habría que repetir cada precio todos los días: unos 6 millones de filas diarias en lugar de 7 millones por mes.

**Costo:** no se ve si la diferencia cambia dentro del mes. Un producto que un día estuvo en oferta de lista aparece con su precio promedio, no con el de ese día.

**Descartada:** *guardar por día solo el resumen:* igual hay que calcular todos los días para resumirlos.
