-- La descripción de cada producto de la canasta en cada comercio, lista para
-- aplicarle las reglas: mayúsculas, sin acentos ni signos, y sin lo que confunde
-- ("S/AZUCAR" no es azúcar, "SAB. QUESO" no es queso).
with limpias as (
    select
        id_comercio,
        ean,
        descripcion,
        marca,
        regexp_replace(upper(strip_accents(descripcion)), '[^A-Z0-9]+', ' ', 'g') as texto
    from {{ ref('stg_productos') }}
    where ean in (select ean from {{ ref('int_canasta') }})
),

sin_ingredientes as (
    select
        * exclude (texto),
        regexp_replace(
            texto,
            '\b(SIN|S|C|CON|BAJO EN|0) (AZUCAR(ES|ADO|ADA)?|AZUC?|SAL|SODIO|LACTOSA|GLUTEN|TACC)\b',
            ' ',
            'g'
        ) as texto
    from limpias
)

select
    * exclude (texto),
    trim(regexp_replace(texto, '\bSAB(OR)?( A)? [A-Z]+', ' ', 'g')) as texto
from sin_ingredientes
