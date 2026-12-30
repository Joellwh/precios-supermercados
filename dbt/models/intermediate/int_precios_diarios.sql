-- Cuántos precios de la canasta informó cada bandera cada día: el divisor de K15.
{{ contar_por_dia(
    nombre='precios',
    primero='v.desde',
    excluidos='v.sin_dato',
    dias='(select id_comercio, fecha from ' ~ ref('stg_archivos') ~ ' where informo)'
) }}
