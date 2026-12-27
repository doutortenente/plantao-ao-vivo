{{ config(tags=['depois_de_gerar']) }}
-- Bloco × ordem: cada linha do rascunho da mensagem do chat, pronta. Bloco sem linha não aparece na mensagem. Roda depois de
-- gerar, porque começa pelo que a conferência dos documentos reprovou.
with arquivos as (
    select string_agg(nome, ', ' order by ordem, leito, extensao) as nomes
    from {{ ref('documento_nomes_dos_arquivos') }}
    where documento <> 'mensagem'
),

leitos_por_documento as (
    select
        documento,
        count(*) as quantos,
        string_agg(leito, ', ' order by leito) as leitos,
        case when count(*) = 1 then ' leito' else ' leitos' end as palavra
    from (select leito, unnest(documentos) as documento from {{ ref('preparado_pacientes') }})
    group by documento
),

-- evolução e ficha dos mesmos leitos saem juntas na frase; leito diferente em uma delas, cada uma com a sua conta
feitos as (
    select 1 as ordem, 'a evolução e a ficha-cola de ' || evolucao.quantos || evolucao.palavra as frase, true as no_plural
    from leitos_por_documento as evolucao
    inner join leitos_por_documento as ficha on ficha.leitos = evolucao.leitos
    where evolucao.documento = 'evolucao' and ficha.documento = 'ficha'
    union all
    select
        case documento when 'evolucao' then 1 else 2 end,
        case documento when 'evolucao' then 'a evolução de ' else 'a ficha-cola de ' end || quantos || palavra,
        false
    from leitos_por_documento
    where
        documento in ('evolucao', 'ficha')
        and (
            select count(distinct leitos) <> 1 or count(*) <> 2
            from leitos_por_documento
            where documento in ('evolucao', 'ficha')
        )
    union all
    select
        3,
        case when quantos = 1 then 'a admissão do' else 'as admissões dos' end || palavra || ' ' || leitos,
        quantos > 1
    from leitos_por_documento
    where documento = 'admissao'
),

para_conferir as (
    select leito, ordem, texto
    from {{ ref('regras_itens_para_conferir') }}
),

saida as (
    select
        case when bool_or(feitos.no_plural) or count(feitos.frase) > 1 then 'Saíram ' else 'Saiu ' end
        || coalesce(nullif(array_to_string(list(feitos.frase order by feitos.ordem)[:-2], ', '), '') || ' e ', '')
        || coalesce(last(feitos.frase order by feitos.ordem), 'a planilha de exames')
        || ' (' || any_value(arquivos.nomes) || '); ' as frase
    from arquivos
    left join feitos on true
),

mudancas as (
    select leito, sum(linhas) as linhas
    from {{ ref('regras_mudancas_desde_a_entrega') }}
    group by leito
),

-- a meta numérica está escrita na ordem do plano
condutas as (
    select
        textos.leito,
        textos.numero_do_tema,
        textos.ordem,
        textos.tema,
        rtrim({{ dias_do_antibiotico('trim(textos.texto)', 'plantao.data') }}, ' .;') as conduta
    from {{ ref('preparado_textos_da_evolucao') }} as textos
    cross join {{ ref('preparado_plantao') }} as plantao
    where
        textos.secao = 'plano'
        and regexp_matches(textos.texto, '(?i)\bmeta\b|\balvo\b|[<>]=?\s*\d|[≥≤]\s*\d')
),

linhas as (
    select
        0 as ordem_do_bloco,
        'nao_entregar' as bloco,
        'Não entregar ainda: a conferência achou erro' as titulo,
        row_number() over (order by codigo_de_saida, texto) as ordem,
        leito,
        texto
    from {{ ref('documento_conferencia') }}
    union all
    select
        1, 'abertura', null, 1, null,
        saida.frase || (select count(*) from para_conferir)
        || case when (select count(*) from para_conferir) = 1 then ' item' else ' itens' end || ' para conferir.'
    from saida
    union all
    select
        2, 'mudancas', null, 1, null,
        'Mudou: ' || coalesce(
            (
                select string_agg(
                    'L' || leito || ' (' || linhas || case when linhas = 1 then ' linha)' else ' linhas)' end,
                    ', ' order by leito)
                from mudancas
            ),
            'nada no texto da evolução')
    where exists (
        select 1 from {{ source('bruto', 'textos_entregues') }} where chave_plantao = '{{ var("chave_plantao") }}'
    )
    union all
    select 3, 'alertas', 'Alertas', ordem, leito, 'L' || leito || ': ' || texto
    from {{ ref('regras_alertas_novos') }}
    where not ja_dado
    union all
    select
        3, 'alertas', 'Alertas', max(ordem) + 1, null,
        '(' || case when count(*) = 1 then '1 alerta já dado' else count(*) || ' alertas já dados' end
        || ' na entrega anterior, não ' || case when count(*) = 1 then 'repetido)' else 'repetidos)' end
    from {{ ref('regras_alertas_novos') }}
    having bool_or(ja_dado)
    union all
    select
        4, 'conferir', 'Conferir', row_number() over (order by leito), leito,
        'L' || leito || ': ' || string_agg(rtrim(texto, ' .;'), '; ' order by ordem)
    from para_conferir
    group by leito
    union all
    select
        5, 'conduta', 'Conduta (metas)', row_number() over (order by leito, numero_do_tema, ordem), leito,
        'L' || leito || ' ' || coalesce(tema || ': ', '') || conduta
    from condutas
)

select * from linhas
