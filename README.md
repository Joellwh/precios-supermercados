# Inflación propia con precios de supermercados

Medir la inflación argentina por cuenta propia, con los precios que las cadenas de supermercados informan todos los días al programa Precios Claros (base SEPA), y compararla con el IPC del INDEC.

**Estado:** Fase 0, preparación. El plan completo está en el [roadmap](docs/roadmap.md).

## Qué quiere responder

- ¿Cuánto aumentan los precios por categoría, cadena y región, y en qué se aparta eso del IPC?
- ¿Cuánto varía el precio de un mismo producto entre cadenas y zonas?
- ¿Qué cadena aumenta primero? ¿Las demás la siguen?
- ¿Cuánto pesan las promociones?

## Cómo

Python descarga los datos, BigQuery los guarda, dbt los transforma y prueba, y Looker Studio los muestra.

## Empezar

Con Python 3.12, en PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
python -m src.sepa   # qué días hay publicados ahora en el portal
```

Para probar la conexión a BigQuery, con [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) instalado:

```powershell
gcloud auth application-default login
$env:GCP_PROYECTO = "el-id-del-proyecto"
cd dbt
dbt debug --profiles-dir .
```

## Documentos

- [Roadmap](docs/roadmap.md)
- [Decisiones](docs/decisiones.md)
- [Riesgos](docs/riesgos.md)
