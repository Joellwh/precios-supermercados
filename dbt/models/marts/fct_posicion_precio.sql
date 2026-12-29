-- K09: cuánto más cara o más barata es cada cadena que las demás, en los productos
-- que tiene en común con ellas. 1,05 = 5% más cara.
with contra_las_demas as (
    select
        mes,
        region,
        cadena,
        ean,
        -- Con n cadenas, la distancia al promedio de las otras es la distancia al
        -- promedio de todas multiplicada por n / (n - 1).
        (ln(precio) - avg(ln(precio)) over producto)
        * count(*) over producto / (count(*) over producto - 1) as ln_distancia
    from {{ ref('int_precios_cadena') }}
    window producto as (partition by mes, region, ean)
)

select
    d.mes,
    d.region,
    d.cadena,
    case when grouping(p.codigo_ipc) = 1 then 'Total' else p.codigo_ipc end as codigo_ipc,
    case when grouping(p.codigo_ipc) = 1 then 'Toda la canasta' else p.categoria end as categoria,
    round(exp(avg(d.ln_distancia)), 6) as posicion,
    count(*) as productos
from contra_las_demas as d
inner join {{ ref('dim_productos') }} as p using (ean)
group by grouping sets (
    (d.mes, d.region, d.cadena, p.codigo_ipc, p.categoria), (d.mes, d.region, d.cadena)
)
having grouping(p.codigo_ipc) = 1 or p.codigo_ipc is not null
