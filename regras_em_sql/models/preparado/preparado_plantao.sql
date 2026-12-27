-- O plantão em foco: 1 linha. As posições pedidas são o recorte da folha: 07 h = 0, 19 h = 12, 06 h = 23. A folha começa
-- às 07 h de data_da_folha: a do dia no noturno, a da véspera no diurno, salvo se só o diurno foi pedido.
select
    chave_plantao,
    unidade,
    data,
    turno,
    case when turno = 'diurno' and janela_pedida <> 'diurno' then data - 1 else data end as data_da_folha,
    data_da_prescricao,
    cast(exames_ate as timestamp) as exames_ate,
    janela_pedida,
    case when janela_pedida = 'noturno' then 12 else 0 end as primeira_posicao_pedida,
    case when janela_pedida = 'diurno' then 11 else 23 end as ultima_posicao_pedida,
    cast(consulta_de_exames_em as timestamp) as consulta_de_exames_em,
    length(consulta_de_exames_em) > 10 as consulta_com_hora
from {{ linhas_da_ultima_carga('plantoes') }}
