select
    codigo as codigo_ipc,
    descripcion as categoria_ipc,
    periodo as mes,
    region,
    indice
from {{ source('crudo', 'ipc') }}
