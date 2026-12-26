-- O plantão em foco: 1 linha.
select
    chave_plantao,
    unidade,
    data,
    turno,
    data_da_prescricao,
    cast(exames_ate as timestamp) as exames_ate,
    janela_pedida,
    cast(consulta_de_exames_em as timestamp) as consulta_de_exames_em
from {{ linhas_da_ultima_carga('plantoes') }}
