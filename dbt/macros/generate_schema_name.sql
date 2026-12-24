{# El esquema se llama como dice dbt_project.yml, sin el prefijo que agrega dbt. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name or target.schema }}
{%- endmacro %}
