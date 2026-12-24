-- K17: qué comercios informaron cada día publicado, y por qué faltó el que falta.
with comercios as (
    select distinct id_comercio, empresa from {{ ref('dim_cadenas') }}
),

dias as (
    select distinct fecha from {{ ref('stg_archivos') }}
)

select
    d.fecha,
    c.id_comercio,
    c.empresa,
    coalesce(a.informo, false) as informo,
    case
        when a.informo then 'informó'
        when a.fecha is null then 'sin archivo'
        else 'archivo sin precios actuales'
    end as estado,
    a.actualizado
from dias as d
cross join comercios as c
left join {{ ref('stg_archivos') }} as a using (fecha, id_comercio)
