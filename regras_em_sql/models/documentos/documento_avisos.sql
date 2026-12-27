-- Leito × aviso que não vai na mensagem: o que o Claude resolve antes de entregar, e o que passou do máximo do Conferir.
-- O mesmo aviso de vários itens ("fulano: fora da tabela…") vira uma linha só, com os itens na frente.
with avisos as (
    select leito, codigo, prioridade, texto
    from {{ ref('regras_avisos') }}
    where not e_alerta
    union all
    select leito, 'duvida_do_leitor', 0, texto
    from {{ ref('preparado_itens_para_conferir') }}
),

fora_da_mensagem as (
    select
        leito,
        codigo,
        prioridade,
        nullif(regexp_extract(texto, '^([^:]+): ', 1), '') as item,
        case when item is null then texto else texto[len(item) + 3:] end as resto
    from avisos
    where not exists (
        select 1
        from {{ ref('regras_itens_para_conferir') }} as na_mensagem
        where na_mensagem.leito = avisos.leito and na_mensagem.texto = avisos.texto
    )
)

select
    leito,
    prioridade,
    codigo,
    coalesce('L' || leito, 'entrada') || ' ' || codigo || ': '
    || coalesce(string_agg(item, ', ' order by item) || ': ', '') || resto as texto
from fora_da_mensagem
group by leito, prioridade, codigo, resto
