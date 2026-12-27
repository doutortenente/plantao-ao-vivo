{{ config(tags=['depois_de_gerar']) }}
-- O que reprova os documentos já gravados, uma frase por linha; nenhuma linha → pode entregar. Roda depois de gerar, sobre
-- os fatos que o Python tirou dos arquivos: as folhas de cada leito na ficha (ajustar_ficha_a_uma_folha.py) e a formatação
-- de cada Word (conferir_formato_dos_word.py). codigo_de_saida é o do comando: 3, leito que não coube em 1 folha; 4,
-- formato fora da seed `formato_permitido`: fonte e tamanho aprovados, letra preta, fundo e fio só em cinza, preto ou branco.
with formato as (
    select documento, arquivo, elemento, fonte, tamanho_em_pontos, lower(cor) as cor, quantidade
    from {{ source('bruto', 'formato_dos_documentos') }}
    where chave_plantao = '{{ var("chave_plantao") }}'
),

fora_do_formato as (
    select
        formato.*,
        'letra ' || coalesce(fonte, 'sem fonte definida') || ' '
        || coalesce({{ sem_zeros(numero_br('tamanho_em_pontos', 1)) }}, 'sem tamanho definido') as achado
    from formato
    where
        elemento in ('estilo_normal', 'trecho')
        and not exists (
            select 1
            from {{ ref('formato_permitido') }} as permitido
            where
                permitido.documento = formato.documento
                and permitido.fonte = formato.fonte
                and permitido.tamanho_em_pontos = formato.tamanho_em_pontos
        )
    union all
    select formato.*, 'letra com a cor ' || cor
    from formato
    where elemento in ('estilo_normal', 'trecho') and cor <> '000000'
    union all
    select formato.*, elemento || ' com a cor ' || cor
    from formato
    where
        elemento in ('fundo', 'fio')
        and cor not in ('auto', 'none')
        and not (regexp_full_match(cor, '[0-9a-f]{6}') and cor[1:2] = cor[3:4] and cor[3:4] = cor[5:6])
),

reprovados as (
    select 3 as codigo_de_saida, arquivo, leito, 'L' || leito || ': a ficha não coube em 1 folha' as texto
    from {{ source('bruto', 'folhas_da_ficha') }}
    where chave_plantao = '{{ var("chave_plantao") }}' and (not coube_com_folga or folhas > 1)
    union all
    select
        4,
        arquivo,
        null,
        arquivo || ': ' || achado || ' em ' || quantidade
        || case elemento
            when 'estilo_normal' then ' (estilo Normal)'
            when 'trecho' then ' trecho(s)'
            else ' lugar(es)'
        end || ', fora do aprovado'
    from fora_do_formato
)

-- só os arquivos desta rodada: plantão que deixou de ter ficha ou Word mantém no bruto os fatos da rodada anterior
select codigo_de_saida, leito, texto
from reprovados
where arquivo in (select nome from {{ ref('documento_nomes_dos_arquivos') }})
