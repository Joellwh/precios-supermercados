-- Una bandera nueva tiene que sumarse a seeds/cadenas.csv.
select id_comercio, id_bandera, count(*) as vigencias
from {{ ref('int_vigencias') }}
anti join {{ ref('dim_cadenas') }} using (id_comercio, id_bandera)
group by all
