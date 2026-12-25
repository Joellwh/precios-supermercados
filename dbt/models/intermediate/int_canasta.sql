-- Los EAN de la canasta de cada mes: los que vendieron al menos 5 comercios (R3).
-- Se cuenta por mes y no por día: el 22/12, sin Coto ni La Agrícola, la cuenta de
-- un solo día bajaba de 5.511 productos a 3.736.
with tramos as (
    select distinct
        id_comercio,
        ean,
        date_trunc('month', desde)::date as primer_mes,
        date_trunc('month', hasta)::date as ultimo_mes
    from {{ ref('int_vigencias') }}
    where not es_codigo_interno
),

meses as (
    select
        id_comercio,
        ean,
        unnest(generate_series(primer_mes, ultimo_mes, interval 1 month))::date as mes
    from tramos
)

select mes, ean, count(distinct id_comercio) as comercios
from meses
group by mes, ean
having count(distinct id_comercio) >= 5
