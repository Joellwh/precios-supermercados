-- El precio del mes de cada producto en cada cadena: la mediana de sus sucursales,
-- en cada región y en todo el país. El país incluye las que no se pudieron ubicar.
-- Solo quedan productos que venden al menos dos cadenas.
-- Primero se juntan las sucursales que cobran lo mismo: la mediana directa de todos
-- los precios necesita más memoria con cada mes, y con dos ya no entraba.
with por_region as (
    select p.mes, s.region, c.cadena, p.ean, p.ln_precio, count(*) as sucursales
    from {{ ref('int_precios_mensuales') }} as p
    inner join {{ ref('dim_cadenas') }} as c using (id_comercio, id_bandera)
    inner join {{ ref('dim_sucursales') }} as s using (id_comercio, id_bandera, id_sucursal)
    group by all
),

con_pais as (
    select * from por_region where region <> 'Sin ubicar'
    union all
    select mes, 'País', cadena, ean, ln_precio, sum(sucursales) from por_region group by all
),

acumulados as (
    select
        *,
        sum(sucursales) over (serie order by ln_precio) as acumuladas,
        sum(sucursales) over serie as total
    from con_pais
    window serie as (partition by mes, region, cadena, ean)
),

precios as materialized (
    select
        mes,
        region,
        cadena,
        ean,
        -- Con una cantidad par de sucursales, el promedio de las dos del medio.
        round((
            min(exp(ln_precio)) filter (acumuladas >= total / 2)
            + min(exp(ln_precio)) filter (acumuladas > total / 2)
        ) / 2, 6) as precio,
        any_value(total)::integer as sucursales
    from acumulados
    group by all
),

contra_las_demas as (
    select
        a.mes,
        a.region,
        a.cadena,
        a.ean,
        a.precio,
        a.sucursales,
        median(b.precio) as mediana_demas
    from precios as a
    inner join precios as b
        on a.mes = b.mes and a.region = b.region and a.ean = b.ean and a.cadena <> b.cadena
    group by all
)

select * exclude (mediana_demas)
from contra_las_demas
-- Más de 3 veces lo que cobran las demás, o menos de un tercio, es un error (R9).
where
    precio between mediana_demas / {{ var('distancia_maxima_entre_cadenas') }}
    and mediana_demas * {{ var('distancia_maxima_entre_cadenas') }}
qualify count(*) over (partition by mes, region, ean) > 1
