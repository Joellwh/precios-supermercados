-- depends_on: {{ ref('reglas_categorias') }}
-- La categoría de cada texto. Entre las reglas que coinciden gana la de menor
-- prioridad (1: qué producto es; 2: marcas), después la que aparece primero en el
-- texto ("GALLETITAS CHOCOLATE" es galletita) y después la más larga ("LECHE
-- CORPORAL" le gana a "LECHE").
-- Las reglas de una categoría se juntan en un solo patrón, con las más específicas
-- adelante. Escrito así, como constante, DuckDB lo compila una sola vez: cruzar los
-- textos con la tabla de reglas tardaría minutos.
{% set grupos = [] %}
{% if execute %}
    {% set grupos = run_query(
        "select prioridad, codigo, string_agg(patron, '|' order by contains(patron, '.*') desc, "
        ~ "length(patron) desc, patron) from " ~ ref('reglas_categorias') ~ " group by all order by all"
    ).rows %}
{% endif %}

with textos as materialized (
    select distinct texto from {{ ref('int_descripciones') }}
),

coincidencias as (
    {% for prioridad, codigo, patrones in grupos %}
    select
        texto,
        {{ prioridad }} as prioridad,
        '{{ codigo }}' as codigo,
        regexp_extract(texto, '^(.*?)\b({{ patrones }})', ['antes', 'coincidencia']) as partes
    from textos
    where regexp_matches(texto, '\b({{ patrones }})')
    {% if not loop.last %}union all{% endif %}
    {% else %}
    select texto, 0 as prioridad, '' as codigo, {'antes': '', 'coincidencia': ''} as partes
    from textos
    where false
    {% endfor %}
)

select
    texto,
    arg_min(codigo, orden) as codigo,
    arg_min(partes.coincidencia, orden) as coincidencia
from (
    select
        *,
        (prioridad, length(partes.antes), -length(partes.coincidencia), codigo) as orden
    from coincidencias
)
group by texto
