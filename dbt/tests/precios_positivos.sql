-- T06: la publicación descarta los precios en cero o negativos (R9). El índice usa
-- logaritmos, así que uno solo que pase lo rompería.
select id_comercio, id_bandera, id_sucursal, ean, precio_lista
from {{ ref('int_vigencias') }}
where precio_lista <= 0
