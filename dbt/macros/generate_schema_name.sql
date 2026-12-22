{# Usa o nome do dataset exatamente como configurado (staging, intermediate, marts),
   sem o prefixo que o dbt acrescenta por padrão. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name | trim if custom_schema_name else target.schema }}
{%- endmacro %}
