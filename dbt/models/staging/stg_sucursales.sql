select
    id_comercio,
    id_bandera,
    id_sucursal,
    trim(nombre) as sucursal,
    trim(tipo) as tipo,
    latitud,
    longitud,
    trim(localidad) as localidad,
    trim(provincia) as provincia_informada
from {{ source('crudo', 'catalogo_sucursales') }}
