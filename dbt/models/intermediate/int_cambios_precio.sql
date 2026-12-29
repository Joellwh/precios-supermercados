-- Un renglón por cada cambio del precio de lista de un día para el otro. Si solo
-- cambió la promoción, no cuenta.
select
    v.desde as fecha,
    v.id_comercio,
    v.id_bandera,
    v.id_sucursal,
    v.ean,
    p.codigo_ipc,
    round(v.precio_lista / v.precio_anterior - 1, 6) as variacion
from {{ ref('int_vigencias_encadenadas') }} as v
inner join {{ ref('int_dias_comparables') }} as d
    on v.id_comercio = d.id_comercio and v.desde = d.fecha
inner join {{ ref('int_canasta') }} as c
    on v.ean = c.ean and date_trunc('month', v.desde) = c.mes
inner join {{ ref('dim_productos') }} as p on v.ean = p.ean
where v.precio_lista <> v.precio_anterior
