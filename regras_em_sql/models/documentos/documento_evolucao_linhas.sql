-- Leito × seção × ordem: cada linha da evolução como o Word imprime. `partes` traz o que vai em negrito; `texto` é a
-- mesma linha corrida. `tipo` escolhe o parágrafo do modelo Word. Seção sem dado não sai, menos a de `sai_vazia` na seed
-- (Eventos): dela sai uma linha 'em_branco', para o médico escrever à mão.
with pacientes as (
    select preparado.*, contas.em_suporte_proprio
    from {{ ref('preparado_pacientes') }} as preparado
    inner join {{ ref('contas_paciente') }} as contas on contas.leito = preparado.leito
    where list_contains(preparado.documentos, 'evolucao')
),

-- Um item é "rótulo: valor [destaque]". Itens da mesma linha (bloco + linha) saem na ordem de `item`, com " | " entre eles.
itens_da_folha as (
    select
        pacientes.leito,
        1 as bloco,
        sinais.ordem as linha,
        1 as item,
        sinais.rotulo,
        vitais.texto_do_valor || ' ' || sinais.unidade
        || case
            when sinais.codigo = 'spo2' and not pacientes.em_suporte_proprio
                then coalesce(' (' || pacientes.suporte_de_o2 || ')', '')
            else ''
        end as valor,
        vitais.flags as destaques
    from pacientes
    inner join {{ ref('contas_sinais_vitais') }} as vitais on vitais.leito = pacientes.leito
    inner join {{ ref('sinais_vitais') }} as sinais on sinais.codigo = vitais.codigo
    union all
    select leito, 2, 1, 1, 'Sup O2', suporte_de_o2, []
    from pacientes
    where em_suporte_proprio
    union all
    select leito, 3, 1, 1, 'Peso', {{ numero_br('peso_kg') }} || ' kg', []
    from pacientes
    union all
    select leito, 3, 1, 2, 'Altura', {{ numero_br('altura_cm') }} || ' cm', []
    from pacientes
    union all
    select
        leito, 3, 1, 3, 'Peso predito',
        {{ numero_br('peso_predito', 0) }} || ' kg (VC ' || {{ numero_br(parametro('vc_minimo'), 0) }} || ' - '
            || {{ numero_br(parametro('vc_maximo'), 0) }} || ' ml/kg: ' || vc_minimo || ' - ' || vc_maximo || ' ml)',
        []
    from {{ ref('contas_peso') }}
    union all
    select leito, 4, 1, 1, 'Dieta', dieta, []
    from pacientes
    union all
    select
        pacientes.leito, 5, 1, 1, 'Evacuação',
        {{ juntar(['pacientes.evacuacao', numero_br('nullif(evacuado.soma_ml, 0)') ~ " || ' ml'"], ', ') }}, []
    from pacientes
    left join (
        select leito, sum(soma_ml) as soma_ml
        from {{ ref('contas_itens_do_balanco') }}
        where categoria = 'evacuacao'
        group by leito
    ) as evacuado on evacuado.leito = pacientes.leito
    union all
    select leito, 6, 1, 1, 'Diurese', {{ numero_br('diurese') }} || ' ml', []
    from {{ ref('contas_balanco') }}
    union all
    select
        leito, 6, 1, 2, 'Débito urinário',
        {{ numero_br('debito', 2) }} || ' ml/kg/h em ' || horas || ' h',
        case when kdigo is not null then ['KDIGO ' || kdigo || ' pelo débito'] else [] end
    from {{ ref('contas_debito_urinario') }}
    union all
    -- o item fora do dicionário também sai: entrou na soma do BH
    select
        leito, 7, row_number() over (partition by leito order by menor_posicao, item), 1, nome_impresso,
        {{ numero_br('soma_ml') }} || ' ml', []
    from {{ ref('contas_itens_do_balanco') }}
    where lado = 'perda' and categoria not in ('diurese', 'evacuacao')
    union all
    select
        leito, 8, ordem, 1, nome,
        coalesce(diluicao || ' (' || concentracao || ')', 'sem diluição') || ', '
            || coalesce(
                vazoes || ' ml/h' || coalesce(' (' || doses || ' ' || unidade_da_dose || ')', ''),
                case when vazoes_ilegiveis > 0 then '? ml/h' end,
                'sem vazão na folha'),
        []
    from {{ ref('contas_bombas') }}
    union all
    select leito, 9, ordem, 1, rotulo, texto, []
    from {{ ref('preparado_linhas_extras_do_balanco') }}
    union all
    select leito, 10, 1, 1, 'BH', texto_do_bh, []
    from {{ ref('contas_balanco') }}
),

exames as (
    select
        exames.leito,
        coalesce(analitos.linha_na_evolucao, 'a_mais') as linha,
        coalesce(analitos.rotulo_na_evolucao, analitos.nome_na_planilha) as rotulo,
        exames.texto_da_serie,
        exames.coletado_em,
        exames.coleta_com_hora,
        -- o que o médico pediu a mais entra no fim de "Outros", na ordem em que ele pediu
        coalesce(
            analitos.ordem_na_evolucao,
            100 + list_position(pacientes.exames_a_mais_na_evolucao, exames.analito)) as ordem
    from {{ ref('contas_exames_da_evolucao') }} as exames
    inner join {{ ref('analitos') }} as analitos on analitos.codigo = exames.analito
    inner join pacientes on pacientes.leito = exames.leito
    where
        analitos.linha_na_evolucao is not null
        or list_contains(pacientes.exames_a_mais_na_evolucao, exames.analito)
),

itens_do_laboratorio as (
    select
        leito, cast(linha as integer) as bloco, 1 as linha, ordem as item, rotulo, texto_da_serie as valor,
        [] as destaques
    from exames
    where linha in ('1', '2', '3')
    union all
    -- a data e a hora da coleta vão sempre no rótulo; sem hora no laudo, "?"
    select
        leito, 4, 1, 1,
        'Gaso (' || strftime(max(coletado_em), '%d/%m ')
            || case when bool_and(coleta_com_hora) then strftime(max(coletado_em), '%H:%M') else '?' end || ')',
        string_agg(rotulo || ' ' || texto_da_serie, ' / ' order by ordem),
        []
    from exames
    where linha = 'gaso'
    group by leito
    union all
    select leito, 5, 1, 1, 'Outros', string_agg(rotulo || ' ' || texto_da_serie, ' / ' order by ordem), []
    from exames
    where linha in ('outros', 'a_mais')
    group by leito
    union all
    select leito, 6, 1, 1, 'CLCR (Cockcroft-Gault)', clearance || ' ml/min', []
    from {{ ref('contas_clearance_de_creatinina') }}
),

itens as (
    select
        *,
        row_number() over (partition by leito, secao, bloco, linha order by item) as posicao
    from (
        select 'sinais_vitais_e_balanco' as secao, * from itens_da_folha
        union all
        select 'laboratorio' as secao, * from itens_do_laboratorio
    )
    where valor is not null
),

itens_em_partes as (
    select
        *,
        list_concat(
            case when posicao > 1 then [{{ parte("' | '") }}] else [] end,
            [
                -- no laboratório só o primeiro rótulo da linha vai em negrito, como nas entregas
                {{ parte("rotulo || ':'", "posicao = 1 or secao <> 'laboratorio'") }},
                {{ parte("' ' || valor") }}
            ],
            [{{ parte("' [' || destaque || ']'", 'true') }} for destaque in destaques]
        ) as partes
    from itens
),

textos as (
    select
        lidos.leito,
        lidos.secao,
        lidos.numero_do_tema,
        lidos.tema,
        lidos.ordem,
        {{ dias_do_antibiotico('lidos.texto', 'plantao.data') }} as texto_lido,
        regexp_replace(trim(texto_lido), '\s+', ' ', 'g') as texto
    from {{ ref('preparado_textos_da_evolucao') }} as lidos
    inner join pacientes on pacientes.leito = lidos.leito
    cross join {{ ref('preparado_plantao') }} as plantao
),

-- "//" entre achados com um espaço de cada lado, e ponto no fim da linha
exame_fisico as (
    select
        leito,
        ordem,
        trim(regexp_replace(texto, '\s*//\s*', ' // ', 'g')) as achados,
        achados || case when regexp_matches(achados, '[.;:!]$') then '' else '.' end as linha,
        regexp_extract(linha, '^(?:- )?(?:[^:(]|\([^)]*\)){1,40}:') as rotulo
    from textos
    where secao = 'exame_fisico'
),

-- Tema com uma ordem sai na linha dele, com o texto como lido; com duas ou mais, uma ordem por linha. Profilaxias sai
-- sempre numa linha só. Sem tema, o item é a frase inteira, sem negrito.
plano as (
    select
        *,
        rtrim(texto, ' .;') as sem_ponto,
        min(ordem) over do_tema as comeco,
        row_number() over (partition by leito, numero_do_tema, tema order by ordem) as posicao,
        count(*) over do_tema as quantas,
        quantas = 1 or starts_with({{ sem_acento('tema') }}, 'profilaxia') as numa_linha,
        {{ fechar_frase('sem_ponto', "case when posicao = quantas then '.' else ';' end") }} as ordem_fechada
    from textos
    where secao = 'plano'
    window do_tema as (partition by leito, numero_do_tema, tema)
),

linhas as (
    select leito, secao, bloco, linha, 'normal' as tipo, flatten(list(partes order by posicao)) as partes
    from itens_em_partes
    group by leito, secao, bloco, linha
    union all
    select
        leito, 'exame_fisico', ordem, 0,
        case when starts_with(linha, '- ') then 'item_do_exame' else 'normal' end,
        [{{ parte('rotulo', 'true') }}, {{ parte('linha[length(rotulo) + 1:]') }}]
    from exame_fisico
    union all
    select leito, secao, ordem, 0, 'normal', [{{ parte('texto_lido') }}]
    from textos
    where secao = 'eventos'
    union all
    select
        leito, secao, ordem, 0, 'numerada',
        [
            {{ parte("coalesce(numero_do_tema, row_number() over (partition by leito order by ordem)) || '. '", 'true') }},
            {{ parte('texto') }}
        ]
    from textos
    where secao = 'impressao'
    union all
    select leito, 'plano', ordem, 0, 'numerada', [{{ parte("numero_do_tema || '. ' || texto") }}]
    from plano
    where tema is null
    union all
    select
        leito, 'plano', comeco, 0, 'numerada',
        [
            {{ parte("numero_do_tema || '. ' || tema || ':'", 'true') }},
            {{ parte("case
                when not bool_and(numa_linha) then ''
                when count(*) = 1 then ' ' || max(texto)
                else ' ' || string_agg(ordem_fechada, ' ' order by ordem)
            end") }}
        ]
    from plano
    where tema is not null
    group by leito, comeco, numero_do_tema, tema
    union all
    select
        leito, 'plano', comeco, posicao, 'item_do_plano',
        [{{ parte("'- ' || upper(ordem_fechada[1]) || ordem_fechada[2:]") }}]
    from plano
    where tema is not null and not numa_linha
    union all
    select pacientes.leito, secoes.secao, 0, 0, 'em_branco', []
    from pacientes
    cross join {{ ref('secoes_da_evolucao') }} as secoes
    where secoes.sai_vazia
        and not exists (select 1 from textos where textos.leito = pacientes.leito and textos.secao = secoes.secao)
),

janelas as (
    select
        leito,
        max(rotulo_da_janela) filter (where parte = 'vitais') as dos_vitais,
        max(rotulo_da_janela) filter (where parte = 'balanco') as do_balanco
    from {{ ref('contas_janela') }}
    group by leito
),

secoes as (
    select secao, titulo, ordem from {{ ref('secoes_da_evolucao') }}
    union all
    select 'sinais_vitais_e_balanco', null, 1
)

select
    linhas.leito,
    secoes.ordem as ordem_da_secao,
    linhas.secao,
    coalesce(
        secoes.titulo,
        case
            when janelas.dos_vitais = janelas.do_balanco then 'Sinais vitais + balanço ' || janelas.dos_vitais
            when janelas.do_balanco is null then coalesce('Sinais vitais ' || janelas.dos_vitais, 'Sinais vitais + balanço')
            when janelas.dos_vitais is null then 'Balanço ' || janelas.do_balanco
            else 'Sinais vitais ' || janelas.dos_vitais || ' + balanço ' || janelas.do_balanco
        end || ':'
    ) as titulo_da_secao,
    row_number() over (partition by linhas.leito, linhas.secao order by linhas.bloco, linhas.linha) as ordem,
    linhas.tipo,
    [parte for parte in linhas.partes if parte.texto <> ''] as partes,
    array_to_string([parte.texto for parte in linhas.partes], '') as texto
from linhas
inner join pacientes on pacientes.leito = linhas.leito
inner join secoes on secoes.secao = linhas.secao
left join janelas on janelas.leito = linhas.leito
