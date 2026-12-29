-- Los días en que se puede comparar con el anterior: el comercio informó los dos.
select a.id_comercio, a.fecha
from {{ ref('stg_archivos') }} as a
inner join {{ ref('stg_archivos') }} as b
    on a.id_comercio = b.id_comercio and a.fecha = b.fecha + 1
where a.informo and b.informo
