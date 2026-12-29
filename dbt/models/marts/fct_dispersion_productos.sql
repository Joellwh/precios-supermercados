-- K08: cuánto más caro es el mismo producto en la cadena más cara que en la más
-- barata. Si dos cadenas empatan, figura la primera por orden alfabético.
select
    c.mes,
    c.region,
    c.ean,
    p.descripcion,
    p.codigo_ipc,
    p.categoria,
    count(*) as cadenas,
    round(min(c.precio), 2) as precio_minimo,
    min_by(c.cadena, (c.precio, c.cadena)) as cadena_mas_barata,
    round(max(c.precio), 2) as precio_maximo,
    min_by(c.cadena, (-c.precio, c.cadena)) as cadena_mas_cara,
    round(max(c.precio) / min(c.precio), 6) as dispersion
from {{ ref('int_precios_cadena') }} as c
inner join {{ ref('dim_productos') }} as p using (ean)
group by all
