-- Leito × linha do BALANÇO da ficha: Diurese, as outras perdas com o nome curto e o BH, dois por linha ('par'); embaixo,
-- na largura toda ('larga'), o débito urinário com o KDIGO e a evacuação. Os ganhos não saem.
with itens as (
    select leito, 1 as bloco, 1 as linha, 'Diurese' as rotulo, [{{ parte(numero_br('diurese') ~ " || ' ml'") }}] as valor
    from {{ ref('contas_balanco') }}
    where diurese is not null
    union all
    -- o item fora do dicionário também sai: entrou na soma do BH
    select
        perdas.leito,
        2,
        row_number() over (partition by perdas.leito order by perdas.menor_posicao, perdas.item),
        coalesce(curtos.rotulo_curto, perdas.nome_impresso),
        [{{ parte(numero_br('perdas.soma_ml') ~ " || ' ml'") }}]
    from {{ ref('contas_itens_do_balanco') }} as perdas
    left join {{ ref('rotulos_curtos_do_balanco') }} as curtos on curtos.rotulo = perdas.nome_impresso
    where perdas.lado = 'perda' and perdas.categoria not in ('diurese', 'evacuacao') and perdas.soma_ml is not null
    union all
    select leito, 3, 1, 'BH', [{{ parte("regexp_replace(texto_do_bh, '^([+-]) ', '\\1')", 'true', 'true') }}]
    from {{ ref('contas_balanco') }}
    where texto_do_bh is not null
),

pares as (
    select
        leito,
        [{{ parte('rotulo', 'true') }}] as rotulo,
        valor,
        row_number() over (partition by leito order by bloco, linha) - 1 as posicao
    from itens
),

evacuado as (
    select leito, sum(soma_ml) as soma_ml
    from {{ ref('contas_itens_do_balanco') }}
    where categoria = 'evacuacao'
    group by leito
),

linhas as (
    select
        leito,
        1 as bloco,
        posicao // 2 as linha,
        'par' as tipo,
        any_value(rotulo) filter (where posicao % 2 = 0) as rotulo_1,
        any_value(valor) filter (where posicao % 2 = 0) as valor_1,
        coalesce(any_value(rotulo) filter (where posicao % 2 = 1), []) as rotulo_2,
        coalesce(any_value(valor) filter (where posicao % 2 = 1), []) as valor_2
    from pares
    group by leito, posicao // 2
    union all
    select
        leito, 2, 1, 'larga',
        [{{ parte("'Débito'", 'true') }}],
        list_concat(
            [{{ parte(numero_br('debito', 2) ~ " || ' ml/kg/h em ' || horas || ' h'") }}],
            case
                when kdigo is not null then [{{ parte("'   '") }}, {{ parte("'KDIGO ' || kdigo", 'true', 'true', 'rotulo') }}]
                else []
            end),
        [], []
    from {{ ref('contas_debito_urinario') }}
    where debito is not null
    union all
    select
        pacientes.leito, 3, 1, 'larga',
        [{{ parte("'Evac.'", 'true') }}],
        [{{ parte(juntar(['pacientes.evacuacao', numero_br('nullif(evacuado.soma_ml, 0)')], ', ')) }}],
        [], []
    from {{ ref('preparado_pacientes') }} as pacientes
    left join evacuado on evacuado.leito = pacientes.leito
    where coalesce(pacientes.evacuacao, cast(nullif(evacuado.soma_ml, 0) as varchar)) is not null
)

select
    leito,
    row_number() over (partition by leito order by bloco, linha) as ordem,
    tipo,
    rotulo_1,
    valor_1,
    rotulo_2,
    valor_2
from linhas
where leito in (select leito from {{ ref('documento_ficha_cabecalho') }})
