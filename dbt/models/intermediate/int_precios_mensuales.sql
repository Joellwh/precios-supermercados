-- Precio del mes de cada producto de la canasta en cada sucursal: media geométrica
-- del precio de lista en los días con dato (requerimientos, sección 6, paso 1).
-- Cada vigencia pesa los días que duró dentro del mes. Se guarda el logaritmo: la
-- media geométrica es el promedio de los logaritmos.
with tramos as (
    select
        v.id_comercio,
        v.id_bandera,
        v.id_sucursal,
        v.ean,
        m.mes,
        v.precio_lista,
        v.sin_dato,
        m.informados_hasta,
        greatest(v.desde, m.mes) as desde,
        least(v.hasta, last_day(m.mes)) as hasta
    from {{ ref('int_vigencias') }} as v
    inner join {{ ref('int_comercios_por_mes') }} as m
        on v.id_comercio = m.id_comercio and v.desde <= last_day(m.mes) and v.hasta >= m.mes
    inner join {{ ref('int_canasta') }} as c on m.mes = c.mes and v.ean = c.ean
),

con_dias as (
    select
        * exclude (sin_dato, informados_hasta, desde, hasta),
        informados_hasta[day(hasta) + 1] - informados_hasta[day(desde)]
        - case
            when len(sin_dato) > 0
                then len(list_filter(sin_dato, lambda d: d between desde and hasta))
            else 0
        end as dias
    from tramos
)

select
    mes,
    id_comercio,
    id_bandera,
    id_sucursal,
    ean,
    round(sum(ln(precio_lista) * dias) / sum(dias), 12) as ln_precio,
    sum(dias)::integer as dias
from con_dias
where dias > 0
group by all
