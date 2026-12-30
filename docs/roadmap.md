# Roadmap: inflación propia con los precios diarios de los supermercados

**Duración estimada:** 9 a 11 semanas, 1 a 2 horas por día. Cada fase termina en un entregable que queda en el repo.

**Stack:** Python (descarga y carga), DuckDB (local y en GitHub Actions) y MotherDuck (plan gratuito, para publicar), dbt (modelos, tests, documentación, incrementales y snapshots), GitHub Actions (CI y ejecución programada), Docker y Dagster (segunda etapa de orquestación), Looker Studio (tablero publicado) y Git/GitHub.

**Qué cambia respecto de Olist:** allá el dato era una foto fija de Kaggle cargada una vez. Acá llega un archivo nuevo todos los días, el portal lo pisa a la semana y el volumen no entra entero en la capa gratuita. El proyecto se trata de eso: carga incremental, idempotente y barata, con tests que avisen cuando el dato viene mal.

**Orden y dependencias**

```
0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8
            │           └──→ 6b (Dagster + Docker)
            └──→ 3b (historia desde el archivo comunitario, opcional)
```

La ingesta diaria (Fase 3) tiene que arrancar cuanto antes: cada día que pasa sin guardar el archivo es un día de historia propia que se pierde (ver "Punto de partida").

---

## Punto de partida: lo que se verificó de las fuentes (2026-12-03)

### SEPA (Precios Claros), la fuente principal

- **Se sigue publicando todos los días.** Son dos datasets del portal de datos abiertos del Ministerio de Economía: [Base SEPA](https://datos.produccion.gob.ar/dataset/sepa-precios) (minoristas, la que usamos) y [SEPA Mayorista](https://datos.produccion.gob.ar/dataset/precios-claros-sepa-mayoristas). El archivo del 2026-12-02 se subió ese mismo día a las 13:19 (hora argentina).
- **El portal no guarda historia.** Tiene 7 recursos fijos, uno por día de la semana (`sepa_lunes.zip` … `sepa_domingo.zip`), y cada uno se pisa a los 7 días. Si no lo bajamos nosotros, se pierde.
- **Tamaño:** cada zip pesa entre 320 y 336 MB (los mayoristas, entre 8,6 y 12,9 MB).
- **Formato:** un zip con una carpeta por fecha y adentro un zip por comercio, cada uno con `comercio.csv`, `sucursales.csv` y `productos.csv`. Texto separado por `|`, en UTF-8.
- **Lo que trajo el miércoles 2026-12-02:** 17 comercios, 3.024 sucursales y 15.058.155 filas de precios (una por producto y sucursal). El archivo más grande es el de Carrefour: 3.493.341 filas y 395 MB descomprimido.
- **Columnas de `productos.csv` (17):** comercio, bandera, sucursal, `id_producto` (el código de barras), una marca de si el código es un EAN real, descripción, cantidad y unidad de la presentación, marca, precio de lista, precio por unidad de referencia (kilo, litro) y dos promociones (precio unitario y leyenda).
- **Cadenas que informan:** Carrefour (4 banderas), Changomás (3), Cencosud (Jumbo, Disco, Vea), Día, Coto, La Anónima, Cooperativa Obrera, Toledo, Mariano Max, Comodín, California, Unicoop y La Agrícola Regional. También informan Farmacity, Axion y una estación de servicio, que hay que dejar afuera. Deheza también queda afuera: informa solo 255 productos, casi todos de quiosco (Fase 1).
- **Problemas de calidad visibles a simple vista** (el perfilado completo es la Fase 2):
  - Cada CSV termina con líneas en blanco y una línea de texto "Última actualización: …" que no es un dato.
  - La unidad de presentación viene escrita de al menos 25 formas distintas (`GR`, `gr`, `gr.`, `grm`, `UNI`, `EA`, `UD`, `un.`, `ML`, `cm3`, `cc.`…).
  - Hay productos con código interno y no EAN (por ejemplo, 72.509 filas de Coto): no sirven para comparar entre cadenas.
  - 70 precios en cero (California).
  - 36 sucursales sin provincia, una con "Buenos Aires" en lugar del código ISO (`AR-B`) y 50 con un código que no coincide con sus coordenadas.
  - El archivo de sucursales de Comodín trae saltos de línea en el medio de 25 filas: leído línea por línea, cuenta sucursales de más.
  - Promociones sospechosas: La Agrícola Regional informa una segunda promoción en el 100% de sus filas.
- **Volumen contra un almacenamiento gratuito típico de 10 GB:** sin las tiendas que no son supermercados y solo con EAN válidos quedan 14.505.750 filas y 1.576 MB de CSV **por día**. Guardar todo crudo lo llena en una semana. Agregando por cadena-bandera, provincia y producto quedan 2.109.832 filas por día; por comercio y producto, 135.839. De ahí sale la decisión de diseño más importante del proyecto (Fase 1).
- **Productos comparables entre cadenas:** de 80.103 EAN distintos, 21.340 aparecen en al menos dos comercios y 6.227 en cinco o más. Alcanza de sobra para medir dispersión.
- **Historia anterior:** hay un archivo comunitario ([catdevnull/sepa-precios-metadata](https://github.com/catdevnull/sepa-precios-metadata)) que guarda los zips desde el 2024-08-19. Tiene archivo para 706 de los 836 días hasta el 2026-12-02. El hueco más grande va del 2026-03-18 al 2026-06-30 (105 días) y hay otro del 2026-09-23 al 2026-09-30. Sirve para la Fase 3b, con esos huecos documentados.
- **Riesgo a confirmar en la Fase 0:** el portal podría bloquear a los servidores de GitHub Actions ([riesgos](riesgos.md)).

### IPC del INDEC (para comparar)

- Sigue publicándose con base diciembre 2016. Último dato: octubre de 2026, publicado el 2026-11-12.
- El archivo [`serie_ipc_divisiones.csv`](https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_divisiones.csv) trae nivel general, las 12 divisiones COICOP, bienes y servicios y las categorías (estacional, núcleo, regulados), para las 6 regiones y el total nacional, mensual desde diciembre de 2016: 14.994 filas. Viene separado por `;`, en Latin-1 y con coma decimal.
- La API de series de tiempo de datos.gob.ar tiene el nivel general al día, pero las divisiones por región llegan solo hasta agosto de 2026: conviene leer el CSV del INDEC.
- Las regiones del IPC (GBA, Pampeana, NEA, NOA, Cuyo, Patagonia) no son provincias: GBA es la Ciudad más 24 partidos del conurbano. Para comparar por región hay que asignar cada sucursal a una región del INDEC.

### Cotización del dólar (BCRA)

- La API del BCRA responde sin registro. `estadisticascambiarias/v1.0/Cotizaciones/USD` dio 1.615,00 para el 2026-12-02 (el parámetro `limit` tiene que estar entre 10 y 1000). `estadisticas/v4.0/monetarias` tiene el tipo de cambio minorista (variable 4: 1.643,53) y el mayorista de referencia (variable 5: 1.617,59), diarios y con historia desde 2010 y 2002.

### Antecedentes

[RodrigoSchmitz1/precios_sepa](https://github.com/RodrigoSchmitz1/precios_sepa) también usa SEPA con dbt y BigQuery, orientado a comparar precios para comprar. Este proyecto se enfoca en la medición: comparación metodológica con el IPC por división y región, y quién aumenta primero.

---

## Fase 0: Preparación y cuentas

- [x] Verificar las fuentes (sección anterior).
- [x] Estructura del repo, entorno de Python (dbt-bigquery, pytest, ruff) y proyecto dbt vacío.
- [x] CI: estilo, tests y validación del proyecto dbt.
- [x] README inicial, `docs/decisiones.md` y `docs/riesgos.md`.
- [x] Cambio de BigQuery a DuckDB y MotherDuck, para no depender de una tarjeta (D-004).
- [x] Repo `precios-supermercados` en GitHub, conectado al local.
- [x] CI en verde en GitHub.
- [x] Leer SEPA desde GitHub Actions: el portal no bloquea (falta una descarga completa, en la Fase 3).
- [x] Conexión de dbt a DuckDB local probada con `dbt debug`.
- [x] GitHub Project con una tarjeta por fase.
- [x] Cuenta de MotherDuck en el plan Lite, sin tarjeta, y conexión probada con `dbt debug`.
- [x] Looker Studio conectado a MotherDuck con una tabla de prueba: conector PostgreSQL con SSL, consulta personalizada y un gráfico de barras.

📦 Repo con estructura, CI en verde y conexiones probadas

## Fase 1: Requerimientos y KPIs

*Cubre: convertir preguntas de negocio en métricas con fórmula y reglas.*

- [x] Stakeholders ficticios (por ejemplo, un equipo de análisis económico, un área de compras de una cadena y un medio de periodismo de datos) con 3 a 5 preguntas cada uno.
- [x] Método del índice propio: canasta de EAN comparables, índice de precios encadenado (media geométrica de las variaciones de precio, como los índices con datos de escáner), qué hacer con altas, bajas y faltantes, y cómo mapear productos a divisiones COICOP.
- [x] Qué precio usar: lista, promoción o el menor de los dos.
- [x] Mapa de sucursal a región del INDEC.
- [x] Decisión de grano y almacenamiento: qué se guarda crudo, dónde y por cuánto tiempo, y qué grano se guarda para siempre (por ejemplo, intervalos de vigencia de cada precio: una fila nueva solo cuando el precio cambia). Con el costo estimado en GB por mes.
- [x] Diccionario de KPIs: inflación propia por división, cadena y región; brecha contra el IPC; dispersión de un mismo EAN; frecuencia de cambios de precio; quién aumenta primero; peso de las promociones.
- [x] Bocetos del tablero y criterios de aceptación.

📦 `docs/01_requerimientos.md`, `docs/kpi_diccionario.md`

## Fase 2: Perfilado

- [x] Notebook que perfile dos o más días seguidos de SEPA, con funciones testeadas.
- [x] Cuántos precios cambian de un día al otro (define si los intervalos de vigencia resuelven el volumen).
- [x] Estabilidad de las claves: ¿una sucursal conserva su id? ¿un EAN cambia de descripción?
- [x] Catálogo de unidades de medida y su normalización; precios absurdos; promociones raras; sucursales sin provincia.
- [x] Cada hallazgo con gravedad y decisión, y la lista de tests de dbt que salen de ahí.

📦 `docs/02_calidad_datos.md`, `notebooks/02_perfilado.ipynb`

## Fase 3: Ingesta incremental

*Cubre: carga incremental, idempotencia y costo.*

- [x] **Adelantada a la Fase 2, para no perder más días:** descarga diaria con reintentos, control de tamaño, CRC y fecha, y copia de cada zip original en una release del repo por mes (D-010).
- [x] Copia de trabajo en Parquet, comprimida y con un archivo por fecha, hecha a partir de las releases.
- [x] Carga por fecha: volver a correr un día reemplaza ese día, no lo duplica. DuckDB lee los Parquet con vistas en lugar de copiarlos (D-014).
- [x] Tabla de control de cargas: fecha, filas, duración, resultado y error. Las filas por comercio están en `crudo.archivos`.
- [x] IPC con una carga propia, más chica.
- [x] Dólar desde un archivo bajado a mano, una vez por mes ([D-015](decisiones.md)).
- [x] Publicación en MotherDuck como vigencias, con los días en orden (D-016).
- [x] Token de MotherDuck como secreto de GitHub, nunca en el código.
- [x] Días 10 al 14 de diciembre, recuperados del archivo comunitario ([detalle](ingesta.md#los-días-10-al-14-de-diciembre)).
- [x] Primera publicación: los días 2 al 21 de diciembre ([contraste](ingesta.md#la-publicación-en-motherduck)).
- [ ] Ejecución programada diaria de la carga. Publicó el 22 de diciembre lanzada a mano; falta verla completa por horario.

📦 `docs/ingesta.md` y la historia propia cargada desde el 2026-12-02

## Fase 3b (opcional): Historia desde el archivo comunitario

- [ ] Cargar los días disponibles desde 2024-08-19 con el mismo código de la Fase 3, sin guardar el crudo.
- [ ] Los huecos (los 105 días de 2026 y los cortos) quedan marcados y el índice no los interpola sin avisar.

📦 Serie larga para comparar con el IPC mensual

## Fase 4: Modelado con dbt

*Cubre: modelos por capas, incrementales, snapshots y documentación.*

- [x] Reevaluar dbt 2 antes de escribir modelos: sigue la 1.12 (D-017).
- [x] Capas `staging` → `intermediate` → `marts`, con fuentes declaradas y control de frescura.
- [x] Primeros marts: cadenas y cobertura diaria (K17).
- [x] Dimensión de sucursales, con su región del INDEC.
- [x] Canasta de cada mes y dimensión de productos, con su categoría del IPC (D-007).
- [x] Revisar una muestra de 200 productos y publicar el porcentaje de aciertos: 99%.
- [x] Índice propio (K01 a K04) y comparación con el IPC (K05 y K06). La primera variación sale con enero de 2027.
- [ ] Modelos incrementales para los precios (estrategia `delete+insert` por fecha).
- [ ] Snapshot SCD tipo 2 de productos y sucursales (cambios de descripción, de dirección, sucursales que cierran).
- [ ] Dimensión de fecha; hecho de precios diarios o de intervalos de vigencia.
- [x] Precios entre cadenas: dispersión y posición (K08 y K09).
- [x] Movimientos de precios: frecuencia, sentido y tamaño de los cambios (K10 a K12).
- [x] Promociones: parte de los precios y descuento mediano (K15 y K16).
- [ ] Marts: secuencia de aumentos entre cadenas.
- [ ] `dbt docs` publicado con el linaje.

📦 `docs/03_modelo.md` y el proyecto dbt

## Fase 5: Pruebas y calidad

- [ ] Tests de dbt: unicidad, no nulos, relaciones, valores aceptados y tests propios (precio positivo, variación diaria sospechosa, cantidad de comercios del día).
- [ ] Tests unitarios de dbt para la lógica del índice con datos armados a mano.
- [ ] Tests de Python para la descarga y el parseo.
- [ ] Validar el índice propio contra un cálculo hecho por fuera (por ejemplo, en un notebook) para un mes.
- [ ] CI que corre `dbt build` sobre una muestra chica de datos en cada pull request.

📦 `docs/04_calidad.md`

## Fase 6: Orquestación

- [ ] Flujo diario de punta a punta: descarga → carga → `dbt build` → aviso si algo falla o si no hubo archivo.
- [ ] Qué pasa si el portal no publica un día, si publica tarde o si un comercio no aparece.

📦 Pipeline que corre solo todos los días

## Fase 6b: Dagster y Docker

- [ ] El mismo flujo como *assets* de Dagster (con la integración de dbt), particionado por fecha, para reprocesar un día desde la interfaz.
- [ ] Imagen Docker que corre igual en la PC y en la nube.
- [ ] Comparación honesta con la versión de GitHub Actions: qué se gana y qué cuesta.

📦 `docs/05_orquestacion.md`

## Fase 7: Tablero

- [ ] Looker Studio conectado a los marts publicados en MotherDuck (tablas chicas y agregadas, para no gastar las horas gratuitas).
- [ ] Páginas: inflación propia contra el IPC, por cadena y región, dispersión de precios, quién aumenta primero, promociones.
- [ ] Contrastar con los criterios de aceptación y prueba con otra persona.
- [ ] Link público.

📦 Tablero publicado y `docs/06_tablero.md`

## Fase 8: Documentación y despliegue

- [ ] Entornos `dev` (DuckDB local) y `prod` (MotherDuck), como *targets* de dbt.
- [ ] README final con arquitectura, link al tablero, hallazgos verificados contra los datos y costo mensual real.
- [ ] `CHANGELOG.md` y el tag `v1.0.0`.

📦 `docs/07_despliegue.md`

## Durante todo el proyecto: gestión

- [ ] Ramas por funcionalidad y pull requests con el CI en verde.
- [ ] `docs/decisiones.md`: cada decisión, por qué, cuánto cuesta y qué se descartó.
- [ ] `docs/riesgos.md`: riesgos, bloqueos y cómo se destrabaron.
- [ ] Seguir el uso de MotherDuck todos los meses.
