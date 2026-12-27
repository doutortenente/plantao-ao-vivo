-- Um leito por linha, só quem tem célula de balanço. Balanço = soma das células; o rodapé da folha só confere.
-- diurese nula = nenhuma célula de diurese legível, que não é o mesmo que diurese 0. Ganhos ou perdas nulos = há célula
-- ilegível no lado e nenhum volume que se leia: o BH não se calcula e sai "?". Lado sem célula nenhuma soma 0.
with somas as (
    select
        leito,
        coalesce(sum(soma_ml) filter (where lado = 'ganho'), 0) as ganhos_lidos,
        coalesce(sum(soma_ml) filter (where lado = 'perda'), 0) as perdas_lidas,
        coalesce(sum(ilegiveis) filter (where lado = 'ganho'), 0) as ganhos_ilegiveis,
        coalesce(sum(ilegiveis) filter (where lado = 'perda'), 0) as perdas_ilegiveis,
        sum(soma_ml) filter (where categoria = 'diurese') as diurese,
        coalesce(sum(ilegiveis) filter (where categoria = 'diurese'), 0) as diurese_ilegiveis
    from {{ ref('contas_itens_do_balanco') }}
    group by leito
),

lados as (
    select
        *,
        case when ganhos_lidos > 0 or ganhos_ilegiveis = 0 then ganhos_lidos end as ganhos,
        case when perdas_lidas > 0 or perdas_ilegiveis = 0 then perdas_lidas end as perdas
    from somas
)

select
    leito,
    ganhos,
    perdas,
    diurese,
    diurese_ilegiveis,
    ganhos - perdas as bh,
    coalesce(
        case when ganhos >= perdas then '+ ' else '- ' end || {{ numero_br('abs(ganhos - perdas)') }} || ' ml',
    '?') as texto_do_bh
from lados
