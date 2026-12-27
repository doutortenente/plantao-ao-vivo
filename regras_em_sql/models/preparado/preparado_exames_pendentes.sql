-- Leito × pedido ainda sem resultado, com os dos plantões anteriores do paciente. O pedido antigo só vale até um plantão
-- seguinte dizer o que ainda falta: o mesmo laudo relido ou, sem o identificador, a mesma coleta de novo entre os pendentes ou
-- todos os exames do pedido com resultado nela. Outro exame da mesma coleta não prova que este saiu.
with pedidos as (
    select *, row_number() over (order by chave_plantao, leito, solicitado_em, exames) as pedido
    from {{ linhas_do_historico('exames_pendentes', 'solicitado_em') }}
),

releituras as (
    {% for tabela, momento in [
        ('exames_pendentes', 'solicitado_em'), ('exames_de_laboratorio', 'coletado_em'), ('culturas', 'coletado_em')
    ] -%}
    select
        leito, data_do_plantao, turno_do_plantao, identificador_do_laudo, colhido_em,
        {{ 'true' if tabela == 'exames_pendentes' else 'false' }} as entre_os_pendentes
    from {{ linhas_do_historico(tabela, momento) }}
    union all
    {% endfor -%}
    -- laudo relido em que não sobrou nada para transcrever
    select leituras.leito, leituras.data_do_plantao, leituras.turno_do_plantao, laudos.identificador_do_laudo, null, false
    from {{ linhas_da_ultima_carga('laudos_lidos', todos_os_plantoes=true) }} as laudos
    inner join {{ ref('preparado_leituras_do_paciente') }} as leituras on leituras.chave_plantao = laudos.chave_plantao
),

-- o nome do exame que voltou. No painel e na cultura, um nome dentro do outro basta ("GASOMETRIA STAT", "HEMOCULTURA 1"); no
-- analito tem de ser o pedido inteiro ("PCR" não é "PCR para tuberculose")
resultados as (
    select
        lidos.leito, lidos.data_do_plantao, lidos.turno_do_plantao, lidos.colhido_em, lidos.identificador_do_laudo,
        false as pode_ser_parte, unnest([replace(lidos.analito, '_', ' '), lidos.nome_no_laudo]) as nome
    from {{ linhas_do_historico('exames_de_laboratorio', 'coletado_em') }} as lidos
    union all
    select
        lidos.leito, lidos.data_do_plantao, lidos.turno_do_plantao, lidos.colhido_em, lidos.identificador_do_laudo,
        true, analitos.grupo
    from {{ linhas_do_historico('exames_de_laboratorio', 'coletado_em') }} as lidos
    inner join {{ ref('analitos') }} as analitos on analitos.codigo = lidos.analito
    where analitos.grupo in ('HEMOGRAMA', 'GASOMETRIA', 'URINA TIPO I')
    union all
    select leito, data_do_plantao, turno_do_plantao, colhido_em, identificador_do_laudo, true, exame
    from {{ linhas_do_historico('culturas', 'coletado_em') }}
),

-- "UREIA, HEMOGRAMA (já há resultado)" → "UREIA" e "HEMOGRAMA"
exames_do_pedido as (
    select *
    from (
        select
            pedido, leito, data_do_plantao, turno_do_plantao, colhido_em, identificador_do_laudo,
            unnest(string_split(regexp_replace(exames, '\([^)]*\)', '', 'g'), ',')) as exame
        from pedidos
    )
    where {{ so_palavras('exame') }} <> ''
),

que_voltaram as (
    select pedido
    from (
        select
            pedidos.pedido,
            exists (
                select 1
                from resultados
                where
                    resultados.leito = pedidos.leito
                    and resultados.colhido_em = pedidos.colhido_em
                    and (resultados.data_do_plantao, resultados.turno_do_plantao)
                    > (pedidos.data_do_plantao, pedidos.turno_do_plantao)
                    -- com o identificador nos dois lados, quem decide é o laudo
                    and (resultados.identificador_do_laudo is null or pedidos.identificador_do_laudo is null)
                    and case
                        when resultados.pode_ser_parte
                            then {{ contem_o_nome('pedidos.exame', 'resultados.nome') }}
                                or {{ contem_o_nome('resultados.nome', 'pedidos.exame') }}
                        else {{ so_palavras('resultados.nome') }} = {{ so_palavras('pedidos.exame') }}
                    end
            ) as voltou
        from exames_do_pedido as pedidos
    )
    group by pedido
    having bool_and(voltou)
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
where
    not exists (
        select 1
        from releituras
        where
            releituras.leito = pedidos.leito
            and (releituras.data_do_plantao, releituras.turno_do_plantao) > (pedidos.data_do_plantao, pedidos.turno_do_plantao)
            and coalesce(
                releituras.identificador_do_laudo = pedidos.identificador_do_laudo,
                releituras.entre_os_pendentes and releituras.colhido_em = pedidos.colhido_em)
    )
    and pedidos.pedido not in (select pedido from que_voltaram)
