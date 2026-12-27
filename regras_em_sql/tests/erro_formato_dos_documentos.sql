{{ config(tags=['depois_de_gerar']) }}
-- O Word gravado, contra a seed `formato_permitido`: fonte e tamanho aprovados, letra preta, fundo e fio só em cinza, preto
-- ou branco. Os fatos são de conferir_formato_dos_word.py; por isso roda depois de gerar.
with fatos as (
    select documento, arquivo, elemento, fonte, tamanho_em_pontos, lower(cor) as cor, quantidade
    from {{ source('bruto', 'formato_dos_documentos') }}
    where chave_plantao = '{{ var("chave_plantao") }}'
),

reprovados as (
    select
        fatos.*,
        'letra ' || coalesce(fonte, 'sem fonte definida') || ' '
        || coalesce({{ sem_zeros(numero_br('tamanho_em_pontos', 1)) }}, 'sem tamanho definido') as achado
    from fatos
    where
        elemento in ('estilo_normal', 'trecho')
        and not exists (
            select 1
            from {{ ref('formato_permitido') }} as permitido
            where
                permitido.documento = fatos.documento
                and permitido.fonte = fatos.fonte
                and permitido.tamanho_em_pontos = fatos.tamanho_em_pontos
        )
    union all
    select fatos.*, 'letra com a cor ' || cor
    from fatos
    where elemento in ('estilo_normal', 'trecho') and cor <> '000000'
    union all
    select fatos.*, elemento || ' com a cor ' || cor
    from fatos
    where
        elemento in ('fundo', 'fio')
        and cor not in ('auto', 'none')
        and not (regexp_full_match(cor, '[0-9a-f]{6}') and cor[1:2] = cor[3:4] and cor[3:4] = cor[5:6])
)

select
    *,
    arquivo || ': ' || achado || ' em ' || quantidade
    || case elemento
        when 'estilo_normal' then ' (estilo Normal)'
        when 'trecho' then ' trecho(s)'
        else ' lugar(es)'
    end || ', fora do aprovado' as mensagem
from reprovados
