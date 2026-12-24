# Inflación propia con precios de supermercados

Medir la inflación argentina por cuenta propia, con los precios que las cadenas de supermercados informan todos los días al programa Precios Claros (base SEPA), y compararla con el IPC del INDEC.

**Estado:** Fase 4 en curso: los precios desde el 2 de diciembre y el IPC están en MotherDuck, y se están escribiendo los [modelos de dbt](docs/03_modelo.md). Los archivos diarios de SEPA se guardan solos en las [releases](https://github.com/Joellwh/precios-supermercados/releases) desde diciembre de 2026. El plan completo está en el [roadmap](docs/roadmap.md).

## Qué quiere responder

- ¿Cuánto aumentan los precios por categoría, cadena y región, y en qué se aparta eso del IPC?
- ¿Cuánto varía el precio de un mismo producto entre cadenas y zonas?
- ¿Qué cadena aumenta primero? ¿Las demás la siguen?
- ¿Cuánto pesan las promociones?

## Cómo

Python descarga los datos, dbt los transforma y prueba sobre DuckDB, las tablas finales se publican en MotherDuck y Looker Studio las muestra. Todo con planes gratuitos y sin tarjeta ([D-004](docs/decisiones.md)).

## Empezar

Con Python 3.12, en PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1   # si Windows no deja correr scripts, usar .venv\Scripts\dbt.exe, .venv\Scripts\pytest.exe, etc.
pip install -r requirements.txt
pytest
python -m src.sepa   # qué días hay publicados ahora en el portal
python -m src.carga --maximo 1   # baja y carga un día de precios (unos 330 MB)
python -m src.ipc   # baja y carga el IPC del INDEC
python -m src.dolar data/dolar.json   # carga el dólar, bajado a mano (docs/ingesta.md)
python -m src.publicacion   # publica en MotherDuck lo que falte (necesita el token)
python -m src.ubicaciones   # averigua dónde está cada sucursal nueva (necesita el token)
```

Para correr los modelos y sus tests contra una copia local ([detalle](docs/03_modelo.md)):

```powershell
python -m src.publicacion --destino data/nube.duckdb
python -m src.ubicaciones --destino data/nube.duckdb
cd dbt
dbt build --profiles-dir .
```

Contra MotherDuck, con un token de la cuenta (nunca en el código):

```powershell
$env:MOTHERDUCK_TOKEN = "el-token"
dbt build --profiles-dir . --target motherduck
```

## Documentos

- [Roadmap](docs/roadmap.md)
- [Requerimientos](docs/01_requerimientos.md) y [diccionario de KPIs](docs/kpi_diccionario.md)
- [Calidad de datos](docs/02_calidad_datos.md) y [notebook de perfilado](notebooks/02_perfilado.ipynb)
- [Ingesta](docs/ingesta.md)
- [Modelo de datos](docs/03_modelo.md)
- [Decisiones](docs/decisiones.md)
- [Riesgos](docs/riesgos.md)
