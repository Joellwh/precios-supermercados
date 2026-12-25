-- T07: los códigos que empiezan con 2 son de cada cadena (Q09). El mismo número es
-- un producto distinto en cada una, así que no pueden estar en la canasta.
select ean
from {{ ref('int_canasta') }}
where ean between 2000000000000 and 2999999999999
