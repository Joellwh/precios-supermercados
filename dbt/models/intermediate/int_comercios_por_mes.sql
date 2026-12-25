-- Los comercios que entran en cada mes: el mes tiene que tener 20 días con datos y
-- el comercio, haber informado 15 (R8).
with informes as (
    select id_comercio, fecha, date_trunc('month', fecha)::date as mes
    from {{ ref('stg_archivos') }}
    where informo
),

meses as (
    select mes, max(fecha) < last_day(mes) as es_provisorio
    from informes
    group by mes
    having count(distinct fecha) >= {{ var('dias_minimos_mes') }}
),

comercios as (
    select id_comercio, mes, list(day(fecha)) as dias
    from informes
    group by id_comercio, mes
    having count(*) >= {{ var('dias_minimos_comercio') }}
)

select
    c.id_comercio,
    c.mes,
    m.es_provisorio,
    len(c.dias) as dias_con_datos,
    -- Cuántos días informó hasta cada día del mes: el elemento 1 es "hasta el día
    -- 0", el 2 "hasta el 1"… Con una resta se sabe cuántos informó entre dos fechas.
    list_transform(
        range(0, 32), lambda dia: len(list_filter(c.dias, lambda d: d <= dia))
    ) as informados_hasta
from comercios as c
inner join meses as m using (mes)
