select
    id_comercio,
    id_bandera,
    id_sucursal,
    ean,
    -- Los EAN de 13 dígitos que empiezan con 2 son internos de cada cadena (R3).
    ean between 2000000000000 and 2999999999999 as es_codigo_interno,
    precio_lista,
    precio_promo,
    desde,
    hasta,
    sin_dato
from {{ source('crudo', 'vigencias') }}
