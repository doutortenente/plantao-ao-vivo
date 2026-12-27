-- Uma linha por cultura com resultado.
select
    leito,
    cast(coletado_em as timestamp) as coletado_em,
    length(coletado_em) > 10 as coleta_com_hora,
    cast(liberado_em as timestamp) as liberado_em,
    length(liberado_em) > 10 as liberacao_com_hora,
    exame,
    resultado,
    identificador_do_laudo,
    fonte,
    pagina
from {{ linhas_da_ultima_carga('culturas') }}
