select
    id_comercio,
    id_bandera,
    id_sucursal,
    trim(nombre) as sucursal,
    trim(tipo) as tipo,
    tipo = 'Web' or nombre ilike '%ecommerce%' as es_web,
    -- Toda la Argentina está al sur y al oeste: una sucursal viene sin el signo menos.
    -abs(latitud) as latitud,
    -abs(longitud) as longitud,
    trim(localidad) as localidad,
    trim(provincia) as provincia_informada
from {{ source('crudo', 'catalogo_sucursales') }}
