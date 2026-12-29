{# K10, K11 y K12 por cadena y categoría. `periodo` es la expresión que agrupa los
   días: el día mismo o su mes. #}
{% macro movimientos_de_precios(periodo, nombre) %}
with comparaciones as (
    select
        {{ periodo }} as {{ nombre }},
        c.cadena,
        if(grouping(d.codigo_ipc) = 1, 'Total', d.codigo_ipc) as codigo_ipc,
        sum(d.comparaciones) as comparaciones
    from {{ ref('int_comparaciones_diarias') }} as d
    inner join {{ ref('dim_cadenas') }} as c using (id_comercio, id_bandera)
    group by grouping sets (({{ periodo }}, c.cadena, d.codigo_ipc), ({{ periodo }}, c.cadena))
),

cambios as (
    select
        {{ periodo }} as {{ nombre }},
        c.cadena,
        if(grouping(d.codigo_ipc) = 1, 'Total', d.codigo_ipc) as codigo_ipc,
        count(*) as cambios,
        count(*) filter (d.variacion > 0) as aumentos,
        round(median(d.variacion) filter (d.variacion > 0), 6) as aumento_mediano,
        round(median(d.variacion) filter (d.variacion < 0), 6) as baja_mediana
    from {{ ref('int_cambios_precio') }} as d
    inner join {{ ref('dim_cadenas') }} as c using (id_comercio, id_bandera)
    group by grouping sets (({{ periodo }}, c.cadena, d.codigo_ipc), ({{ periodo }}, c.cadena))
)

select
    p.{{ nombre }},
    p.cadena,
    p.codigo_ipc,
    coalesce(k.categoria, 'Toda la canasta') as categoria,
    p.comparaciones::bigint as comparaciones,
    coalesce(m.cambios, 0) as cambios,
    coalesce(m.aumentos, 0) as aumentos,
    round(coalesce(m.cambios, 0) / p.comparaciones, 6) as frecuencia,
    round(m.aumentos / m.cambios, 6) as parte_aumentos,
    m.aumento_mediano,
    m.baja_mediana
from comparaciones as p
left join cambios as m using ({{ nombre }}, cadena, codigo_ipc)
left join {{ ref('categorias') }} as k on p.codigo_ipc = k.codigo
where p.codigo_ipc is not null
{% endmacro %}
