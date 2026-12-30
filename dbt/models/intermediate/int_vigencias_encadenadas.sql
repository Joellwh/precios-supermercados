-- Cada vigencia de un producto de la canasta con el precio de lista que tenía el
-- día anterior en esa sucursal. Si ese día el producto faltó, o es la primera
-- vez que aparece, no hay con qué comparar y queda vacío.
with vigencias as (
    select *
    from {{ ref('int_vigencias') }}
    where ean in (select ean from {{ ref('int_canasta') }})
)

select
    a.id_comercio,
    a.id_bandera,
    a.id_sucursal,
    a.ean,
    a.desde,
    a.hasta,
    a.sin_dato,
    a.precio_lista,
    a.precio_promo,
    -- Más del doble o menos de la mitad de un día para el otro es un error (R9).
    case
        when
            a.precio_lista / b.precio_lista
            between 1 / {{ var('variacion_maxima') }} and {{ var('variacion_maxima') }}
            then b.precio_lista
    end as precio_anterior
from vigencias as a
left join vigencias as b
    on
        a.id_comercio = b.id_comercio
        and a.id_bandera = b.id_bandera
        and a.id_sucursal = b.id_sucursal
        and a.ean = b.ean
        and a.desde = b.hasta + 1
        and not b.esta_abierta
