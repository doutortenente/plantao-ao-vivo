-- As células do bloco PENDENTES NO SITE, uma linha em branco depois das culturas: um pedido sem resultado por linha.
with inicios as (
    select abas.aba, abas.leito, max(culturas.linha) + 2 as linha
    from {{ ref('documento_planilha_abas') }} as abas
    inner join {{ ref('documento_planilha_culturas') }} as culturas on culturas.aba = abas.aba
    group by abas.aba, abas.leito
),

celulas as (
    select aba, linha, 'PENDENTES NO SITE' as texto, 'titulo_do_bloco' as elemento
    from inicios
    union all
    select
        inicios.aba,
        inicios.linha + row_number() over (
            partition by inicios.aba order by pendentes.solicitado_em nulls last, pendentes.exames),
        coalesce({{ dia_e_hora('pendentes.solicitado_em', 'pendentes.pedido_com_hora') }} || ': ' || pendentes.exames, 'nenhum'),
        'texto'
    from inicios
    left join {{ ref('preparado_exames_pendentes') }} as pendentes on pendentes.leito = inicios.leito
)

select
    aba,
    linha,
    0 as coluna,
    0 as ultima_coluna,
    texto,
    cast(null as double) as numero,
    elemento,
    cast(null as varchar) as cor_do_fundo,
    cast(null as varchar) as formato_do_numero,
    cast(null as double) as altura
from celulas
