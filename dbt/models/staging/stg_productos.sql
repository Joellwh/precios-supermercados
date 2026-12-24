select
    id_comercio,
    ean,
    trim(descripcion) as descripcion,
    trim(marca) as marca
from {{ source('crudo', 'catalogo_productos') }}
