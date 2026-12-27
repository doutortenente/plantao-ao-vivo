-- Leito × bloco × rótulo × ordem: a prescrição INTEIRA, uma linha por item, com o nome do remédio em negrito. O bloco é o da
-- seed `rotulos_da_prescricao`: 'infusoes' e 'sistemas' na coluna 2, 'direita' na coluna 3. O SN sai em dois blocos, e
-- `se_necessario_na_direita` diz em qual variante cada um vale. O item `fora_da_ficha` não sai e é contado no aviso
-- prescricao_fora_da_ficha (sem 'cuidado' na lista de preparado_prescricao, eles saem no bloco 'esquerda').
with pacientes as (
    select leito
    from {{ ref('documento_ficha_cabecalho') }}
),

prescritos as (
    select
        itens.leito,
        case when itens.tipo = 'cuidado' and itens.situacao = 'em_uso' then 'cuidado' else itens.rotulo_impresso end as rotulo,
        itens.ordem,
        cast(itens.ordem as varchar) as item,
        -- a água da sonda sai na linha da dieta por sonda
        case
            when itens.tipo = 'agua_pela_sonda' then coalesce(
                min(itens.ordem) filter (where itens.dieta_por_sonda and itens.tipo = 'dieta')
                    over (partition by itens.leito, itens.rotulo_impresso),
                itens.ordem)
            else itens.ordem
        end as linha,
        -- suporte, diálise e cuidado não são remédio: sem negrito
        itens.tipo not in ('suporte_ventilatorio', 'dialise', 'cuidado') as nome_em_negrito,
        itens.nome,
        -- antibiótico suspenso leva o dia que a fonte traz, sem contar de novo
        case
            when itens.situacao = 'suspenso' then regexp_replace(
                itens.complemento, '\(I: (\d{2}/\d{2})/\d{4}',
                '(' || coalesce('D' || itens.dia_final_do_antibiotico || ', ', '') || 'I: \1', 'g')
            else {{ dias_do_antibiotico('itens.complemento', 'plantao.data') }}
        end as complemento
    from {{ ref('preparado_prescricao') }} as itens
    inner join pacientes on pacientes.leito = itens.leito
    cross join {{ ref('preparado_plantao') }} as plantao
    where not itens.fora_da_ficha
),

linhas as (
    -- bomba: o que corre agora; a sequência das vazões fica na evolução
    select
        bombas.leito,
        rotulos.codigo as rotulo,
        1 as origem,
        bombas.ordem as linha,
        ['bomba-' || bombas.droga] as itens,
        [
            {{ parte('bombas.nome_na_ficha', 'true') }},
            {{ parte(juntar([
                "' ' || coalesce(bombas.diluicao, 'sem diluição')",
                "coalesce(" ~ sem_zeros(numero_br('bombas.ultima_vazao', 1))
                    ~ " || ' ml/h', case when bombas.vazoes_ilegiveis > 0 then '? ml/h' end, 'sem vazão na folha')",
                sem_zeros(numero_br('bombas.ultima_dose', 3)) ~ " || ' ' || bombas.unidade_da_dose",
            ], '  ·  ')) }}
        ] as partes
    from {{ ref('contas_bombas') }} as bombas
    inner join pacientes on pacientes.leito = bombas.leito
    inner join {{ ref('rotulos_da_prescricao') }} as rotulos on rotulos.texto = bombas.grupo
    union all
    select
        leito,
        rotulo,
        2,
        linha,
        list(item order by ordem),
        flatten(list(
            list_concat(
                case when ordem <> linha then [{{ parte("'  ·  '") }}] else [] end,
                [{{ parte('nome', 'nome_em_negrito') }}, {{ parte("coalesce(' ' || regexp_replace(complemento, '^· *', ' ·  '), '')") }}])
            order by ordem <> linha, ordem))
    from prescritos
    group by leito, rotulo, linha
    union all
    select
        pesos.leito, 'vm', 3, 1, [],
        [{{ parte(
            "'VC ' || " ~ numero_br(parametro('vc_minimo'), 0) ~ " || ' - ' || " ~ numero_br(parametro('vc_maximo'), 0)
            ~ " || ' ml/kg (PP ' || " ~ numero_br('pesos.peso_predito', 0)
            ~ " || ' kg): ' || pesos.vc_minimo || ' - ' || pesos.vc_maximo || ' ml'") }}]
    from {{ ref('contas_peso') }} as pesos
    inner join pacientes on pacientes.leito = pesos.leito
    where pesos.peso_predito is not null
)

select
    linhas.leito,
    rotulos.bloco,
    rotulos.ordem as ordem_do_rotulo,
    row_number() over (partition by linhas.leito, rotulos.bloco, rotulos.ordem order by linhas.origem, linhas.linha) as ordem,
    linhas.rotulo as codigo_do_rotulo,
    -- na coluna 2 o rótulo é a célula cinza do lado; nas outras, título de seção
    case
        when rotulos.bloco in ('infusoes', 'sistemas') then [{{ parte('rotulos.texto', 'true', tamanho='rotulo') }}]
        else [{{ parte('rotulos.texto', 'true') }}]
    end as rotulo,
    case when linhas.rotulo = 'sn' then rotulos.bloco = 'direita' end as se_necessario_na_direita,
    linhas.itens,
    [parte for parte in linhas.partes if parte.texto <> ''] as partes
from linhas
inner join {{ ref('rotulos_da_prescricao') }} as rotulos on rotulos.codigo = linhas.rotulo
