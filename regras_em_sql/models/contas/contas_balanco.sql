-- Um leito por linha, só quem tem célula de balanço. Balanço = soma das células; o rodapé da folha só confere.
-- diurese nula = nenhuma célula de diurese legível, que não é o mesmo que diurese 0.
with somas as (
    select
        leito,
        coalesce(sum(soma_ml) filter (where lado = 'ganho'), 0) as ganhos,
        coalesce(sum(soma_ml) filter (where lado = 'perda'), 0) as perdas,
        sum(soma_ml) filter (where categoria = 'diurese') as diurese,
        coalesce(sum(ilegiveis) filter (where categoria = 'diurese'), 0) as diurese_ilegiveis
    from {{ ref('contas_itens_do_balanco') }}
    group by leito
)

select
    leito,
    ganhos,
    perdas,
    diurese,
    diurese_ilegiveis,
    ganhos - perdas as bh,
    case when ganhos >= perdas then '+ ' else '- ' end || {{ numero_br('abs(ganhos - perdas)') }} || ' ml' as texto_do_bh
from somas
