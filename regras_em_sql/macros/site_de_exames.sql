{#
  Tabela de site_de_exames com as colunas pedidas, tudo texto. O esquema só existe depois do primeiro
  `plantao buscar-laudos`; sem ele (ou sem a tabela), as mesmas colunas com 0 linhas.
#}
{% macro linhas_do_site(tabela, colunas) -%}
{%- set origem = source('site_de_exames', tabela) -%}
{%- if execute and adapter.get_relation(origem.database, origem.schema, origem.identifier) is not none -%}
(select {{ colunas | join(', ') }}, _dlt_load_id from {{ origem }})
{%- else -%}
(
    select
        {% for coluna in colunas + ['_dlt_load_id'] -%}
        cast(null as varchar) as {{ coluna }}{{ ',' if not loop.last }}
        {% endfor -%}
    where false
)
{%- endif -%}
{%- endmacro %}


{# Nome de paciente como a busca compara: maiúsculo, sem acento, só letras, espaço simples. #}
{% macro nome_comparado(col) -%}
trim(regexp_replace(upper(strip_accents({{ col }})), '[^A-Z]+', ' ', 'g'))
{%- endmacro %}


{# "/Date(<milissegundos>)/" do site → data e hora de Brasília (sem horário de verão desde 2019), sem fuso. #}
{% macro data_do_site(col) -%}
epoch_ms(try_cast(regexp_extract({{ col }}, '-?\d{10,}') as bigint)) - interval 3 hours
{%- endmacro %}
