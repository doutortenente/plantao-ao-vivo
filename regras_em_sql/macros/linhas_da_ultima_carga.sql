{#
  Linhas de bruto.<tabela> da última carga de cada plantão: as que têm o mesmo _dlt_load_id da linha dele em
  bruto.plantoes. Tabela que ficou vazia na recarga não deixa linha velha. Só vale para o que entra na carga da
  leitura (documentos_gerados, formato_dos_documentos, folhas_da_ficha e textos_entregues têm carga própria).
#}
{% macro linhas_da_ultima_carga(tabela, todos_os_plantoes=false) -%}
(
    select linhas.*
    from {{ source('bruto', tabela) }} as linhas
    inner join {{ source('bruto', 'plantoes') }} as plantao_carregado
        on plantao_carregado.chave_plantao = linhas.chave_plantao
        and plantao_carregado._dlt_load_id = linhas._dlt_load_id
    {% if not todos_os_plantoes -%}
    where linhas.chave_plantao = '{{ var("chave_plantao") }}'
    {%- endif %}
)
{%- endmacro %}
