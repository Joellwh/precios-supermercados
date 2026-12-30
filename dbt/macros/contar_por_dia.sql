{# Cuántos precios de la canasta cumplen algo cada día, por bandera y categoría.
   Contarlos día por día obligaría a repetir cada precio todos los días. En su lugar,
   cada vigencia suma 1 el primer día y resta 1 el día después del último: el
   acumulado da la cuenta.

   primero: desde qué día cuenta cada vigencia.
   excluidos: lista de días de la vigencia que no cuentan.
   dias: tabla con los días de cada comercio en los que se cuenta. #}
{% macro contar_por_dia(nombre, primero, excluidos, dias) %}
with tramos as (
    select
        v.id_comercio,
        v.id_bandera,
        p.codigo_ipc,
        c.mes,
        greatest({{ primero }}, c.mes) as primero,
        least(v.hasta, last_day(c.mes)) as ultimo,
        case when len(v.sin_dato) > 0 then {{ excluidos }} end as excluidos
    from {{ ref('int_vigencias_encadenadas') }} as v
    inner join {{ ref('int_canasta') }} as c
        on v.ean = c.ean and v.desde <= last_day(c.mes) and v.hasta >= c.mes
    inner join {{ ref('dim_productos') }} as p on v.ean = p.ean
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

excluidos_por_dia as (
    select id_comercio, id_bandera, codigo_ipc, fecha, count(*) as cantidad
    from (
        select * exclude (excluidos), unnest(excluidos) as fecha
        from tramos
        where excluidos is not null
    )
    where fecha between primero and ultimo
    group by all
),

dias as (
    select g.*, d.fecha
    from (select distinct id_comercio, id_bandera, codigo_ipc, mes from movimientos) as g
    inner join {{ dias }} as d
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
    (a.cantidad - coalesce(e.cantidad, 0))::integer as {{ nombre }}
from acumulados as a
left join excluidos_por_dia as e
    on
        a.id_comercio = e.id_comercio
        and a.id_bandera = e.id_bandera
        and a.codigo_ipc is not distinct from e.codigo_ipc
        and a.fecha = e.fecha
where a.cantidad > coalesce(e.cantidad, 0)
{% endmacro %}
