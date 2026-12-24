-- Reconstruye cuántos precios había cada día y los compara con los que contó la
-- publicación. Cuenta las vigencias que se abren y se cierran en lugar de
-- repetir cada una por día, que serían cientos de millones de filas.
with movimientos as (
    select id_comercio, desde as fecha, count(*) as cantidad
    from {{ ref('int_vigencias') }}
    group by all
    union all
    select id_comercio, hasta + 1, -count(*)
    from {{ ref('int_vigencias') }}
    group by all
),

ausencias as (
    select id_comercio, unnest(sin_dato) as fecha, 1 as cantidad
    from {{ ref('int_vigencias') }}
    where len(sin_dato) > 0
),

ausencias_por_dia as (
    select id_comercio, fecha, count(*) as cantidad from ausencias group by all
),

abiertas as (
    select a.fecha, a.id_comercio, sum(m.cantidad) as cantidad
    from {{ ref('stg_archivos') }} as a
    inner join movimientos as m
        on a.id_comercio = m.id_comercio and m.fecha <= a.fecha
    where a.informo
    group by all
),

reconstruido as (
    select b.fecha, sum(b.cantidad - coalesce(s.cantidad, 0)) as precios
    from abiertas as b
    left join ausencias_por_dia as s using (id_comercio, fecha)
    group by all
)

select fecha, p.precios as publicados, r.precios as reconstruidos
from {{ source('crudo', 'publicaciones') }} as p
full join reconstruido as r using (fecha)
where p.precios is distinct from r.precios
