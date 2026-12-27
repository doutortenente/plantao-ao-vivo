-- Leito × origem × início: o D de cada antibiótico citado nos textos e na prescrição, com o dia de início = D0. O D do
-- suspenso é o que a fonte traz. É a mesma conta da macro dias_do_antibiotico, que escreve o D dentro dos textos.
with textos as (
    select leito, 'evolucao' as origem, texto from {{ ref('preparado_textos_da_evolucao') }}
    union all
    select leito, 'quadro_da_ficha' as origem, texto from {{ ref('preparado_quadros_da_ficha') }}
),

trechos as (
    select
        leito,
        origem,
        unnest(regexp_extract_all(texto, '\((?:D\d+ final, )?I: \d{2}/\d{2}/\d{4}')) || ')' as trecho
    from textos
),

citados as (
    select
        leito,
        origem,
        trecho,
        cast(try_strptime(regexp_extract(trecho, 'I: (.{10})', 1), '%d/%m/%Y') as date) as inicio,
        contains(trecho, 'final') as suspenso,
        try_cast(regexp_extract(trecho, 'D(\d+) final', 1) as integer) as dia_final
    from trechos
    union all
    select
        leito,
        'prescricao' as origem,
        case when situacao = 'suspenso' and dia_final_do_antibiotico is not null
            then '(D' || dia_final_do_antibiotico || ' final, I: ' else '(I: '
        end || strftime(inicio_do_antibiotico, '%d/%m/%Y') || ')' as trecho,
        inicio_do_antibiotico as inicio,
        situacao = 'suspenso' as suspenso,
        dia_final_do_antibiotico as dia_final
    from {{ ref('preparado_prescricao') }}
    where inicio_do_antibiotico is not null
)

select distinct
    citados.leito,
    citados.origem,
    citados.inicio,
    case
        when citados.suspenso then citados.dia_final
        when citados.inicio <= plantao.data then date_diff('day', citados.inicio, plantao.data)
    end as dia,
    citados.suspenso,
    citados.trecho
from citados
cross join {{ ref('preparado_plantao') }} as plantao
