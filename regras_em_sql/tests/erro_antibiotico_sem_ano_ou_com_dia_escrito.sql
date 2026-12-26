-- O D é conta do banco, e ela precisa do ano. Só passam "(I: dd/mm/aaaa)" e, no suspenso, "(D7 final, I: dd/mm/aaaa)".
with textos as (
    select leito, 'textos_da_evolucao, ' || secao as onde, texto from {{ ref('preparado_textos_da_evolucao') }}
    union all
    select leito, 'quadros_da_ficha, ' || quadro as onde, texto from {{ ref('preparado_quadros_da_ficha') }}
),

sobras as (
    select
        *,
        regexp_replace(
            regexp_replace(texto, '\(D\d+ final, I: \d{2}/\d{2}/\d{4}', '', 'g'), 'I: \d{2}/\d{2}/\d{4}', '', 'g'
        ) as sobra
    from textos
)

select
    leito,
    'L' || leito || ', ' || onde || ': antibiótico com D escrito ou com início sem ano ("' || texto[1:70] || '")' as mensagem
from sobras
where regexp_matches(sobra, '\(\s*D\s*[\d?]|[(,;]\s*I:|\bI:\s*\d')
