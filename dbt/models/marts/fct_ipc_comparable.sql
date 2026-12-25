-- Los índices del INDEC de las categorías que cubre SEPA y su total, el IPC
-- comparable (K05): solo las de comparación directa, con los pesos del IPC. El país
-- es el promedio de las regiones según su parte del gasto, como lo calcula el INDEC.
with categorias as (
    select
        i.mes,
        i.region,
        i.codigo_ipc,
        c.categoria,
        c.comparacion,
        i.indice,
        p.peso
    from {{ ref('stg_ipc') }} as i
    inner join {{ ref('categorias') }} as c on i.codigo_ipc = c.codigo and c.comparacion <> 'fuera'
    inner join {{ ref('pesos_ipc') }} as p on i.codigo_ipc = p.codigo and i.region = p.region
),

regiones as (
    select mes, region, codigo_ipc, categoria, comparacion, indice from categorias
    union all
    select
        mes,
        region,
        'Total',
        'Total comparable',
        'directa',
        sum(indice * peso) / sum(peso)
    from categorias
    where comparacion = 'directa'
    group by mes, region
),

con_pais as (
    select * from regiones
    union all
    select
        r.mes,
        'País',
        r.codigo_ipc,
        r.categoria,
        r.comparacion,
        sum(r.indice * p.peso) / sum(p.peso)
    from regiones as r
    inner join {{ ref('pesos_regiones') }} as p using (region)
    group by all
)

select
    a.*,
    a.indice / b.indice - 1 as variacion,
    a.indice / c.indice - 1 as variacion_interanual
from con_pais as a
left join con_pais as b
    on a.mes = b.mes + interval 1 month and a.region = b.region and a.codigo_ipc = b.codigo_ipc
left join con_pais as c
    on a.mes = c.mes + interval 12 month and a.region = c.region and a.codigo_ipc = c.codigo_ipc
