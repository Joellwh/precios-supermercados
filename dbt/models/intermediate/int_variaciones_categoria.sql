-- Variación mensual de cada categoría: media geométrica de los productos, todos con
-- el mismo peso (paso 4). Hay tres vistas:
-- - Todas las cadenas en una región: cada producto de cada cadena pesa igual.
-- - Una cadena en una región.
-- - Una cadena en todo el país: promedia todas sus sucursales, también las que no
--   se pudieron ubicar.
with por_cadena as (
    select
        mes,
        coalesce(region, 'País') as region,
        cadena,
        codigo_ipc,
        ean,
        sum(suma_ln_variacion) / sum(sucursales) as ln_variacion,
        sum(sucursales) as comparaciones
    from {{ ref('int_variaciones_producto') }}
    group by grouping sets (
        (mes, region, cadena, codigo_ipc, ean), (mes, cadena, codigo_ipc, ean)
    )
)

select
    mes,
    region,
    coalesce(cadena, 'Todas') as cadena,
    codigo_ipc,
    avg(ln_variacion) as ln_variacion,
    count(distinct ean) as productos,
    sum(comparaciones)::bigint as comparaciones
from por_cadena
where region <> 'Sin ubicar'
group by grouping sets ((mes, region, cadena, codigo_ipc), (mes, region, codigo_ipc))
-- El total del país no sale de acá: suma las regiones con los pesos del INDEC.
having not (region = 'País' and grouping(cadena) = 1)
