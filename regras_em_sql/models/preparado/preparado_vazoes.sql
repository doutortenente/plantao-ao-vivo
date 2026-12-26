-- Leito × droga × hora: a vazão da folha.
select
    leito,
    {{ sem_acento('droga') }} as droga,
    hora,
    {{ posicao_da_hora('hora') }} as posicao,
    {{ numero_lido('ml_por_hora') }} as ml_por_hora,
    ml_por_hora as texto_lido,
    ml_por_hora = '?' as ilegivel,
    fonte,
    pagina
from {{ linhas_da_ultima_carga('vazoes_das_bombas') }}
