-- K15 y K16: qué parte de los precios está en promoción y con qué descuento, por
-- día, cadena y categoría. Una cadena sin ninguna promoción en todo el mes no las
-- informa: su porcentaje queda vacío, no en cero (R4).
with precios as (
    select
        d.fecha,
        c.cadena,
        if(grouping(d.codigo_ipc) = 1, 'Total', d.codigo_ipc) as codigo_ipc,
        sum(d.precios) as precios
    from {{ ref('int_precios_diarios') }} as d
    inner join {{ ref('dim_cadenas') }} as c using (id_comercio, id_bandera)
    group by grouping sets ((d.fecha, c.cadena, d.codigo_ipc), (d.fecha, c.cadena))
),

promociones as (
    select
        d.fecha,
        c.cadena,
        if(grouping(d.codigo_ipc) = 1, 'Total', d.codigo_ipc) as codigo_ipc,
        d.descuento,
        sum(d.precios) as precios
    from {{ ref('int_promociones_diarias') }} as d
    inner join {{ ref('dim_cadenas') }} as c using (id_comercio, id_bandera)
    group by grouping sets (
        (d.fecha, c.cadena, d.descuento, d.codigo_ipc), (d.fecha, c.cadena, d.descuento)
    )
),

acumuladas as (
    select
        *,
        sum(precios) over (grupo order by descuento) as hasta_aca,
        sum(precios) over grupo as total
    from promociones
    window grupo as (partition by fecha, cadena, codigo_ipc)
),

resumen as (
    select
        fecha,
        cadena,
        codigo_ipc,
        any_value(total) as en_promocion,
        -- Con una cantidad par de precios, el promedio de los dos del medio.
        (
            min(descuento) filter (hasta_aca >= total / 2)
            + min(descuento) filter (hasta_aca > total / 2)
        ) / 2 as descuento_mediano
    from acumuladas
    group by all
),

informan as (
    select distinct cadena, date_trunc('month', fecha) as mes from promociones
)

select
    p.fecha,
    p.cadena,
    p.codigo_ipc,
    coalesce(k.categoria, 'Toda la canasta') as categoria,
    p.precios::bigint as precios,
    i.cadena is not null as informa_promociones,
    if(i.cadena is not null, coalesce(r.en_promocion, 0), null)::bigint as en_promocion,
    round(
        if(i.cadena is not null, coalesce(r.en_promocion, 0), null) / p.precios, 6
    ) as parte_en_promocion,
    round(r.descuento_mediano, 6) as descuento_mediano
from precios as p
left join resumen as r using (fecha, cadena, codigo_ipc)
left join informan as i on p.cadena = i.cadena and date_trunc('month', p.fecha) = i.mes
left join {{ ref('categorias') }} as k on p.codigo_ipc = k.codigo
where p.codigo_ipc is not null
