select
    latitud,
    longitud,
    id_provincia,
    id_partido,
    partido
from {{ source('crudo', 'ubicaciones') }}
