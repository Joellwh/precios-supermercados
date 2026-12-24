select
    id_comercio,
    id_bandera,
    cadena,
    empresa
from {{ ref('cadenas') }}
