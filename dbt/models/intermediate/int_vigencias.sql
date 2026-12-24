-- Vigencias con fecha de fin. Una abierta vale hasta el último día que informó
-- su comercio, no hasta hoy: si Coto deja de informar, sus precios no siguen
-- contando (R7).
with ultimo_informe as (
    select id_comercio, max(fecha) as ultimo_dia
    from {{ ref('stg_archivos') }}
    where informo
    group by id_comercio
)

select
    v.id_comercio,
    v.id_bandera,
    v.id_sucursal,
    v.ean,
    v.es_codigo_interno,
    v.precio_lista,
    v.precio_promo,
    v.desde,
    coalesce(v.hasta, u.ultimo_dia) as hasta,
    v.hasta is null as esta_abierta,
    v.sin_dato
from {{ ref('stg_vigencias') }} as v
inner join ultimo_informe as u using (id_comercio)
