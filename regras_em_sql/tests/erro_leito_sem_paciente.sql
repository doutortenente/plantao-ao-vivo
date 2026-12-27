-- Linha com leito que não está em pacientes.json sumiria da conta e da ficha. São todos os arquivos da leitura com leito.
{% set arquivos = [
    'situacoes_da_alergia', 'alergias', 'sinais_vitais', 'balanco_celulas', 'rodape_do_balanco', 'linhas_extras_do_balanco',
    'bombas_de_infusao', 'vazoes_das_bombas', 'prescricao', 'suspensoes_do_plano_anterior', 'exames_de_laboratorio',
    'culturas', 'exames_pendentes', 'textos_da_evolucao', 'quadros_da_ficha', 'itens_para_conferir', 'alertas_do_plantao',
    'admissoes', 'textos_da_admissao'
] -%}
with linhas as (
    {% for arquivo in arquivos -%}
    select '{{ arquivo }}' as arquivo, leito from {{ linhas_da_ultima_carga(arquivo) }}
    {{ 'union all' if not loop.last }}
    {% endfor %}
)

select
    leito,
    arquivo,
    'L' || leito || ': ' || count(*) || ' linha(s) em ' || arquivo || '.json, e o leito não está em pacientes.json' as mensagem
from linhas
where leito not in (select leito from {{ ref('preparado_pacientes') }})
group by leito, arquivo
