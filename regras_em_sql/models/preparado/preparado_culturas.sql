-- Leito × cultura com resultado, com as dos plantões anteriores do paciente: laudo já lido não se lê de novo. A cultura de um
-- plantão anterior sai de cena quando um seguinte traz o mesmo laudo ou, sem o identificador, o mesmo exame da mesma coleta.
with lidas as (
    select * from {{ linhas_do_historico('culturas', 'coletado_em') }}
)

select
    lidas.leito,
    lidas.colhido_em as coletado_em,
    length(lidas.coletado_em) > 10 as coleta_com_hora,
    cast(lidas.liberado_em as timestamp) as liberado_em,
    length(lidas.liberado_em) > 10 as liberacao_com_hora,
    lidas.exame,
    lidas.resultado,
    lidas.identificador_do_laudo,
    lidas.fonte,
    lidas.pagina
from lidas
where not exists (
    select 1
    from lidas as relidas
    where
        relidas.leito = lidas.leito
        and (relidas.data_do_plantao, relidas.turno_do_plantao) > (lidas.data_do_plantao, lidas.turno_do_plantao)
        and coalesce(
            relidas.identificador_do_laudo = lidas.identificador_do_laudo,
            relidas.colhido_em = lidas.colhido_em and {{ sem_acento('relidas.exame') }} = {{ sem_acento('lidas.exame') }})
)
