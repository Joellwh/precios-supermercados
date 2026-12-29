-- Cuántos precios se pudieron comparar con los del día anterior: el divisor de la
-- frecuencia de cambio (K10). Contarlos día por día obligaría a repetir cada
-- precio todos los días. En su lugar, cada vigencia suma 1 el primer día que se
-- puede comparar y resta 1 el día después del último: el acumulado da la cuenta.
with tramos as (
    select
        v.id_comercio,
        v.id_bandera,
        p.codigo_ipc,
        v.sin_dato,
        c.mes,
        greatest(if(v.precio_anterior is null, v.desde + 1, v.desde), c.mes) as primero,
        least(v.hasta, last_day(c.mes)) as ultimo
    from {{ ref('int_vigencias_encadenadas') }} as v
    inner join {{ ref('int_canasta') }} as c
        on v.ean = c.ean and v.desde <= last_day(c.mes) and v.hasta >= c.mes
    inner join {{ ref('dim_productos') }} as p on v.ean = p.ean
),

-- Un día sin dato no se puede comparar con el anterior ni con el siguiente.
faltantes as (
    select
        * exclude (sin_dato),
        unnest(list_distinct(list_concat(sin_dato, list_transform(sin_dato, lambda d: d + 1))))
            as fecha
    from tramos
    where len(sin_dato) > 0
),

movimientos as (
    select id_comercio, id_bandera, codigo_ipc, mes, primero as fecha, count(*) as cantidad
    from tramos
    where primero <= ultimo
    group by all
    union all
    select id_comercio, id_bandera, codigo_ipc, mes, ultimo + 1, -count(*)
    from tramos
    where primero <= ultimo
    group by all
),

faltantes_por_dia as (
    select id_comercio, id_bandera, codigo_ipc, fecha, count(*) as cantidad
    from faltantes
    where fecha between primero and ultimo
    group by all
),

dias as (
    select g.*, d.fecha
    from (select distinct id_comercio, id_bandera, codigo_ipc, mes from movimientos) as g
    inner join {{ ref('int_dias_comparables') }} as d
        on g.id_comercio = d.id_comercio and g.mes = date_trunc('month', d.fecha)
),

acumulados as (
    select d.id_comercio, d.id_bandera, d.codigo_ipc, d.fecha, sum(m.cantidad) as cantidad
    from dias as d
    inner join movimientos as m
        on
            d.id_comercio = m.id_comercio
            and d.id_bandera = m.id_bandera
            and d.codigo_ipc is not distinct from m.codigo_ipc
            and d.mes = m.mes
            and d.fecha >= m.fecha
    group by all
)

select
    a.id_comercio,
    a.id_bandera,
    a.codigo_ipc,
    a.fecha,
    (a.cantidad - coalesce(f.cantidad, 0))::integer as comparaciones
from acumulados as a
left join faltantes_por_dia as f
    on
        a.id_comercio = f.id_comercio
        and a.id_bandera = f.id_bandera
        and a.codigo_ipc is not distinct from f.codigo_ipc
        and a.fecha = f.fecha
where a.cantidad > coalesce(f.cantidad, 0)
