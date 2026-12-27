-- Leito × droga × coluna × hora: a vazão escrita na folha; coluna só vem quando a droga tem mais de uma.
-- depois_do_escaneamento, como em preparado_balanco_da_folha.
select
    vazoes.leito,
    {{ sem_acento('vazoes.droga') }} as droga,
    vazoes.coluna,
    vazoes.hora,
    {{ posicao_da_hora('vazoes.hora') }} as posicao,
    {{ numero_lido('vazoes.ml_por_hora') }} as ml_por_hora,
    vazoes.ml_por_hora as texto_lido,
    vazoes.ml_por_hora = '?' as ilegivel,
    coalesce({{ posicao_da_hora('vazoes.hora') }} > pacientes.ultima_posicao_escaneada, false) as depois_do_escaneamento,
    vazoes.fonte,
    vazoes.pagina
from {{ linhas_da_ultima_carga('vazoes_das_bombas') }} as vazoes
left join {{ ref('preparado_pacientes') }} as pacientes on pacientes.leito = vazoes.leito
