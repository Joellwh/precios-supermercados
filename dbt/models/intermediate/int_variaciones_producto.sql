-- Cuánto varió cada producto respecto del mes anterior en cada cadena y región:
-- compara cada sucursal consigo misma (paso 2) y promedia las sucursales de la
-- cadena (paso 3). Quedan la suma y la cantidad para poder juntar regiones.
with variaciones as (
    select
        a.mes,
        a.id_comercio,
        a.id_bandera,
        a.id_sucursal,
        a.ean,
        a.ln_precio - b.ln_precio as ln_variacion
    from {{ ref('int_precios_mensuales') }} as a
    inner join {{ ref('int_precios_mensuales') }} as b
        on a.mes = b.mes + interval 1 month
        and a.id_comercio = b.id_comercio
        and a.id_bandera = b.id_bandera
        and a.id_sucursal = b.id_sucursal
        and a.ean = b.ean
    -- Más del doble o menos de la mitad es un error de carga (R9).
    where abs(a.ln_precio - b.ln_precio) <= ln({{ var('variacion_maxima') }}) + 1e-9
)

select
    v.mes,
    c.cadena,
    s.region,
    p.codigo_ipc,
    v.ean,
    sum(v.ln_variacion) as suma_ln_variacion,
    count(*) as sucursales
from variaciones as v
inner join {{ ref('dim_productos') }} as p on v.ean = p.ean and p.comparacion <> 'fuera'
inner join {{ ref('dim_cadenas') }} as c using (id_comercio, id_bandera)
inner join {{ ref('dim_sucursales') }} as s using (id_comercio, id_bandera, id_sucursal)
group by all
