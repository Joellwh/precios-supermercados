-- El índice propio (K01 a K04) y su brecha contra el IPC (K06), por mes, región,
-- cadena y categoría (requerimientos, sección 6, pasos 5 y 6).
with elementales as (
    select *, exp(ln_variacion) as relativo
    from {{ ref('int_variaciones_categoria') }}
),

mes_base as (
    select min(mes) as mes from {{ ref('int_comercios_por_mes') }}
),

ipc_base as (
    select i.region, i.codigo_ipc, i.indice
    from {{ ref('fct_ipc_comparable') }} as i
    inner join mes_base using (mes)
),

-- Cuánto pesa cada categoría en su región: el peso del INDEC, llevado con el IPC al
-- mes base y con el índice propio de todas las cadenas al mes anterior. Todas las
-- cadenas usan estos mismos pesos, así sus totales se pueden comparar.
pesos as (
    select
        e.mes,
        e.region,
        e.codigo_ipc,
        p.peso * i.indice * exp(coalesce(sum(e.ln_variacion) over anteriores, 0)) as peso,
        r.peso as peso_region
    from elementales as e
    inner join {{ ref('pesos_ipc') }} as p on e.codigo_ipc = p.codigo and e.region = p.region
    inner join {{ ref('pesos_regiones') }} as r on e.region = r.region
    inner join {{ ref('categorias') }} as c on e.codigo_ipc = c.codigo and c.comparacion = 'directa'
    inner join ipc_base as i on e.codigo_ipc = i.codigo_ipc and e.region = i.region
    where e.cadena = 'Todas'
    window anteriores as (
        partition by e.region, e.codigo_ipc
        order by e.mes rows between unbounded preceding and 1 preceding
    )
),

pesos_con_pais as (
    select mes, region, codigo_ipc, peso from pesos
    union all
    select mes, 'País', codigo_ipc, sum(peso * peso_region) from pesos group by all
),

totales as (
    select
        e.mes,
        e.region,
        e.cadena,
        'Total' as codigo_ipc,
        sum(e.relativo * p.peso) / sum(p.peso) as relativo,
        sum(e.productos) as productos,
        sum(e.comparaciones) as comparaciones
    from elementales as e
    inner join pesos_con_pais as p using (mes, region, codigo_ipc)
    group by all
),

regiones as (
    select mes, region, cadena, codigo_ipc, relativo, productos, comparaciones from elementales
    union all
    select * from totales
),

-- El país, con todas las cadenas: las regiones según su parte del gasto.
niveles as (
    select
        *,
        exp(coalesce(sum(ln(relativo)) over (
            partition by region, codigo_ipc
            order by mes rows between unbounded preceding and 1 preceding
        ), 0)) as nivel_anterior
    from regiones
    where cadena = 'Todas'
),

pais as (
    select
        n.mes,
        'País' as region,
        n.cadena,
        n.codigo_ipc,
        sum(n.relativo * r.peso * i.indice * n.nivel_anterior)
        / sum(r.peso * i.indice * n.nivel_anterior) as relativo,
        null::bigint as productos,
        sum(n.comparaciones) as comparaciones
    from niveles as n
    inner join {{ ref('pesos_regiones') }} as r using (region)
    inner join ipc_base as i using (region, codigo_ipc)
    group by all
),

relativos as (
    select * from regiones
    union all
    select * from pais
),

-- Cada serie arranca en 100 el mes anterior a su primera variación.
con_base as (
    select * from relativos
    union all
    select
        (min(mes) - interval 1 month)::date,
        region,
        cadena,
        codigo_ipc,
        null,
        null,
        null
    from relativos
    group by region, cadena, codigo_ipc
),

encadenado as (
    select
        *,
        -- Si a la serie le falta un mes, el índice queda vacío desde ahí: encadenar
        -- como si no hubiera cambiado nada sería inventar un dato (R7).
        case
            when date_diff('month', min(mes) over serie, mes) = count(relativo) over serie
                then 100 * exp(coalesce(sum(ln(relativo)) over serie, 0))
        end as indice
    from con_base
    window serie as (partition by region, cadena, codigo_ipc order by mes)
)

select
    e.mes,
    e.region,
    e.cadena,
    e.codigo_ipc,
    coalesce(c.categoria, 'Total comparable') as categoria,
    coalesce(c.comparacion, 'directa') as comparacion,
    round(e.indice, 6) as indice,
    round(e.relativo - 1, 8) as variacion,
    round(e.indice / d.indice - 1, 8) as variacion_acumulada,
    round(e.indice / a.indice - 1, 8) as variacion_interanual,
    case when e.cadena = 'Todas' then i.variacion end as variacion_ipc,
    case when e.cadena = 'Todas' then round(e.relativo - 1 - i.variacion, 8) end as brecha,
    e.productos,
    e.comparaciones,
    m.es_provisorio
from encadenado as e
left join {{ ref('categorias') }} as c on e.codigo_ipc = c.codigo
left join encadenado as d
    on d.mes = date_trunc('year', e.mes) - interval 1 month
    and (e.region, e.cadena, e.codigo_ipc) = (d.region, d.cadena, d.codigo_ipc)
left join encadenado as a
    on a.mes = e.mes - interval 12 month
    and (e.region, e.cadena, e.codigo_ipc) = (a.region, a.cadena, a.codigo_ipc)
left join {{ ref('fct_ipc_comparable') }} as i
    on (e.mes, e.region, e.codigo_ipc) = (i.mes, i.region, i.codigo_ipc)
left join (
    select distinct mes, es_provisorio from {{ ref('int_comercios_por_mes') }}
) as m on e.mes = m.mes
