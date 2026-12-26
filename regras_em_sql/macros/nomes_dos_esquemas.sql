{# O esquema é o nome escrito no dbt_project.yml, sem o prefixo do alvo: referencia, preparado, contas, regras… #}
{% macro generate_schema_name(custom_schema_name=none, node=none) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
