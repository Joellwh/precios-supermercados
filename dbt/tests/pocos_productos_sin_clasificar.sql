-- Si más del 2% de la canasta queda sin clasificar, faltan reglas en
-- seeds/reglas_categorias.csv.
select count(*) as productos, count(*) filter (codigo_ipc is null) as sin_clasificar
from {{ ref('dim_productos') }}
having count(*) filter (codigo_ipc is null) > 0.02 * count(*)
