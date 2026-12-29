-- K08 resumido: la dispersión del producto típico, por categoría y en total.
select
    mes,
    region,
    case when grouping(codigo_ipc) = 1 then 'Total' else codigo_ipc end as codigo_ipc,
    case when grouping(codigo_ipc) = 1 then 'Toda la canasta' else categoria end as categoria,
    round(median(dispersion), 6) as dispersion_mediana,
    -- Uno de cada diez productos supera este valor.
    round(quantile_cont(dispersion, 0.9), 6) as dispersion_p90,
    count(*) as productos
from {{ ref('fct_dispersion_productos') }}
group by grouping sets ((mes, region, codigo_ipc, categoria), (mes, region))
having grouping(codigo_ipc) = 1 or codigo_ipc is not null
