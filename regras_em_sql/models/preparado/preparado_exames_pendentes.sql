-- Leito × pedido ainda sem resultado, com os dos plantões anteriores do paciente. O pedido antigo só vale enquanto ninguém
-- releu a coleta: um plantão seguinte que traz o mesmo laudo (ou, sem o identificador, a mesma coleta) diz o que ainda falta.
with pedidos as (
    select * from {{ linhas_do_historico('exames_pendentes', 'solicitado_em') }}
),

releituras as (
    {% for tabela, momento in [
        ('exames_pendentes', 'solicitado_em'), ('exames_de_laboratorio', 'coletado_em'), ('culturas', 'coletado_em')
    ] -%}
    select leito, data_do_plantao, turno_do_plantao, identificador_do_laudo, colhido_em
    from {{ linhas_do_historico(tabela, momento) }}
    union all
    {% endfor -%}
    -- laudo relido em que não sobrou nada para transcrever
    select leituras.leito, leituras.data_do_plantao, leituras.turno_do_plantao, laudos.identificador_do_laudo, null
    from {{ linhas_da_ultima_carga('laudos_lidos', todos_os_plantoes=true) }} as laudos
    inner join {{ ref('preparado_leituras_do_paciente') }} as leituras on leituras.chave_plantao = laudos.chave_plantao
)

select
    pedidos.leito,
    pedidos.colhido_em as solicitado_em,
    length(pedidos.solicitado_em) > 10 as pedido_com_hora,
    pedidos.exames,
    pedidos.identificador_do_laudo,
    pedidos.fonte,
    pedidos.pagina
from pedidos
where not exists (
    select 1
    from releituras
    where
        releituras.leito = pedidos.leito
        and (releituras.data_do_plantao, releituras.turno_do_plantao) > (pedidos.data_do_plantao, pedidos.turno_do_plantao)
        and coalesce(
            releituras.identificador_do_laudo = pedidos.identificador_do_laudo, releituras.colhido_em = pedidos.colhido_em)
)
