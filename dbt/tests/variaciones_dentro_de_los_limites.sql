-- T11: ninguna variación mensual a más del doble o a menos de la mitad (R9).
select mes, cadena, region, ean, suma_ln_variacion / sucursales as ln_variacion
from {{ ref('int_variaciones_producto') }}
where abs(suma_ln_variacion / sucursales) > ln({{ var('variacion_maxima') }}) + 1e-9
