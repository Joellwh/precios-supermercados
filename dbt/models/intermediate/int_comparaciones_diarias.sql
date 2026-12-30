-- Cuántos precios se pudieron comparar con los del día anterior: el divisor de la
-- frecuencia de cambio (K10). Un día sin dato no se puede comparar con el anterior
-- ni con el siguiente.
{{ contar_por_dia(
    nombre='comparaciones',
    primero='if(v.precio_anterior is null, v.desde + 1, v.desde)',
    excluidos='list_distinct(list_concat(v.sin_dato, list_transform(v.sin_dato, lambda d: d + 1)))',
    dias=ref('int_dias_comparables')
) }}
