-- Un archivo por comercio y día. La fuente trae una fila por bandera.
select
    fecha,
    id_comercio,
    max(actualizado) as actualizado,
    bool_or(informo) as informo
from {{ source('crudo', 'archivos') }}
group by fecha, id_comercio
