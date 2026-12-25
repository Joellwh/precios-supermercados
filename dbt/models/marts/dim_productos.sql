-- Los productos que estuvieron en la canasta algún mes, con su categoría del IPC.
-- Cada comercio describe el producto a su manera: se clasifica cada descripción y
-- gana la categoría más votada. Si hay empate, queda sin clasificar (D-007).
with votos as (
    select d.ean, t.codigo, count(*) as votos
    from {{ ref('int_descripciones') }} as d
    inner join {{ ref('int_textos_clasificados') }} as t using (texto)
    group by all
),

ganadoras as (
    select
        ean,
        votos,
        sum(votos) over (partition by ean) as votos_totales,
        count(*) over (partition by ean, votos) as empatadas,
        codigo
    from votos
    qualify row_number() over (partition by ean order by votos desc, codigo) = 1
),

descripciones as (
    -- La más larga suele ser la menos abreviada.
    select
        ean,
        arg_max(descripcion, (length(descripcion), descripcion)) as descripcion,
        arg_max(marca, (length(descripcion), descripcion)) as marca
    from {{ ref('int_descripciones') }}
    group by ean
)

select
    d.ean,
    d.descripcion,
    d.marca,
    c.codigo as codigo_ipc,
    coalesce(c.categoria, 'Sin clasificar') as categoria,
    coalesce(c.comparacion, 'fuera') as comparacion,
    round(g.votos / g.votos_totales, 2) as acuerdo
from descripciones as d
left join ganadoras as g on d.ean = g.ean and g.empatadas = 1
left join {{ ref('categorias') }} as c on g.codigo = c.codigo
