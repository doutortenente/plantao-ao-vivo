-- O plantão em foco: 1 linha. As posições pedidas são o recorte da folha: 07 h = 0, 19 h = 12, 06 h = 23.
select
    chave_plantao,
    unidade,
    data,
    turno,
    data_da_prescricao,
    cast(exames_ate as timestamp) as exames_ate,
    janela_pedida,
    case when janela_pedida = 'noturno' then 12 else 0 end as primeira_posicao_pedida,
    case when janela_pedida = 'diurno' then 11 else 23 end as ultima_posicao_pedida,
    cast(consulta_de_exames_em as timestamp) as consulta_de_exames_em,
    length(consulta_de_exames_em) > 10 as consulta_com_hora
from {{ linhas_da_ultima_carga('plantoes') }}
