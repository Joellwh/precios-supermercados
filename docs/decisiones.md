# Registro de decisiones

Cada decisión importante del proyecto: qué se eligió, por qué, cuánto cuesta y qué se descartó. Las más nuevas van abajo.

---

## D-001 · BigQuery con cuenta de facturación, no en modo sandbox

**Fecha:** 2026-12-09 · **Fase:** 0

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

**Por qué:** dbt 2 ya es la versión que se instala por defecto y soporta BigQuery, pero la 1.x [sigue con soporte completo](https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade/upgrading-to-v2) y falta comprobar que la integración con Dagster (Fase 6b) ande bien con la 2. Hoy no hay ningún modelo escrito, así que cambiar más adelante no cuesta nada.

**Costo:** las funciones nuevas van a salir solo en la 2.

---

## D-003 · En la PC, credencial de la sesión y no una clave en un archivo

**Fecha:** 2026-12-09 · **Fase:** 0

**Decisión:** dbt se conecta con la sesión de Google de quien lo corre (`gcloud auth application-default login`). La cuenta de servicio para GitHub Actions se crea recién cuando un flujo la necesite (Fase 3).

**Por qué:** una clave en un archivo no vence y puede terminar publicada por error. Crear hoy una que nadie usa es riesgo sin beneficio.

**Costo:** hay que instalar Google Cloud CLI.
