-- Las sucursales que informaron algún precio, con su región del IPC (R5).
with con_precios as (
    select distinct id_comercio, id_bandera, id_sucursal
    from {{ ref('int_vigencias') }}
)

select
    p.id_comercio,
    p.id_bandera,
    p.id_sucursal,
    s.sucursal,
    s.localidad,
    s.latitud,
    s.longitud,
    r.provincia,
    u.partido,
    coalesce(s.es_web, false) as es_web,
    case
        -- Una tienda web vende en varias regiones: su dirección no dice en cuál.
        when s.es_web or r.region is null then 'Sin ubicar'
        when g.id_partido is not null then 'GBA'
        else r.region
    end as region
from con_precios as p
left join {{ ref('stg_sucursales') }} as s using (id_comercio, id_bandera, id_sucursal)
left join {{ ref('stg_ubicaciones') }} as u
    on s.latitud = u.latitud and s.longitud = u.longitud
left join {{ ref('regiones') }} as r on u.id_provincia = r.id_provincia
left join {{ ref('partidos_gba') }} as g on u.id_partido = g.id_partido
