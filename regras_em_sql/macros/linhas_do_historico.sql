{#
  Linhas de bruto.<tabela> dos pacientes do plantão em foco, nesta leitura e nas dos plantões anteriores
  (preparado_leituras_do_paciente). `leito` é o de agora; `momento` é a coluna com a hora da coleta, que sai em
  colhido_em, sem fuso; carga cresce a cada `plantao gerar`. Com cortadas, vêm as linhas que vale_desde deixou de fora.
#}
{% macro linhas_do_historico(tabela, momento, cortadas=false) -%}
(
    select
        linhas.* exclude (leito, _dlt_load_id, _dlt_id),
        leituras.leito,
        leituras.leito_da_leitura,
        leituras.chave_paciente,
        leituras.data_do_plantao,
        leituras.turno_do_plantao,
        cast(linhas.{{ momento }} as timestamp) as colhido_em,
        cast(linhas._dlt_load_id as double) as carga
    from {{ linhas_da_ultima_carga(tabela, todos_os_plantoes=true) }} as linhas
    inner join {{ ref('preparado_leituras_do_paciente') }} as leituras
        on leituras.chave_plantao = linhas.chave_plantao
        and leituras.leito_da_leitura = linhas.leito
        and cast(linhas.{{ momento }} as timestamp) {{ '<' if cortadas else '>=' }} coalesce(leituras.vale_desde, '-infinity')
)
{%- endmacro %}
