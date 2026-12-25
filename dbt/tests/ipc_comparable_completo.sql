-- Cada mes tiene las 9 categorías y el total en las 6 regiones y en el país. Si al
-- INDEC le falta una, el total saldría de las demás sin avisar.
select mes, count(*) as filas
from {{ ref('fct_ipc_comparable') }}
where indice is not null
group by mes
having count(*) <> 10 * 7
