-- Pedidos ainda sem resultado.
select
    leito,
    cast(solicitado_em as timestamp) as solicitado_em,
    length(solicitado_em) > 10 as pedido_com_hora,
    exames,
    identificador_do_laudo,
    fonte,
    pagina
from {{ linhas_da_ultima_carga('exames_pendentes') }}
