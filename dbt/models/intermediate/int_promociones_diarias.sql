-- Cuántos precios de la canasta estuvieron en promoción cada día, según el descuento.
-- Las promociones son pocas: acá sí se puede repetir cada una todos los días que duró.
with dias as (
    select
        id_comercio,
        id_bandera,
        ean,
        round(1 - precio_promo / precio_lista, 4) as descuento,
        sin_dato,
        unnest(generate_series(desde, hasta, interval 1 day))::date as fecha
    from {{ ref('int_vigencias_encadenadas') }}
    where precio_promo is not null
)

select
    d.id_comercio,
    d.id_bandera,
    p.codigo_ipc,
    d.fecha,
    d.descuento,
    count(*) as precios
from dias as d
inner join {{ ref('int_canasta') }} as c
    on d.ean = c.ean and date_trunc('month', d.fecha) = c.mes
inner join {{ ref('dim_productos') }} as p on d.ean = p.ean
inner join {{ ref('stg_archivos') }} as a
    on d.id_comercio = a.id_comercio and d.fecha = a.fecha and a.informo
where not list_contains(d.sin_dato, d.fecha)
group by all
