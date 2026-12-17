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

**Fecha:** 2026-12-09 · **Fase:** 0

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
- El [plan Lite de MotherDuck](https://motherduck.com/product/pricing/) no pide tarjeta e incluye 10 GB guardados y 10 horas de cómputo por mes. Sin tarjeta, no hay forma de cobrar.
- Looker Studio se conecta a MotherDuck con su conector de PostgreSQL, que es gratis ([documentación](https://motherduck.com/docs/integrations/bi-tools/looker/data-studio/)).
- dbt funciona igual (`dbt-duckdb`): modelos, tests, incrementales y snapshots. Lo aprendido se lleva a cualquier otro motor.

**Costo:** BigQuery no figura en el proyecto, aunque aparece mucho en las búsquedas laborales. MotherDuck guarda solo lo que hace falta publicar, no la historia cruda completa. Si un día se pasan los límites del plan gratuito, el servicio se frena.

**Descartadas:**
- *BigQuery con la prueba gratuita:* dura 90 días; después hay que pasar a una cuenta paga o el proyecto se apaga.
- *BigQuery sandbox:* sin tarjeta, pero las tablas vencen a los 60 días y no admite los incrementales (D-001).
- *Postgres gratuito en la nube (Neon, Supabase):* medio GB, poco para esta escala.
