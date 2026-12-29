-- K10, K11 y K12 por mes: la frecuencia es el promedio diario del mes.
{{ movimientos_de_precios("date_trunc('month', d.fecha)::date", 'mes') }}
