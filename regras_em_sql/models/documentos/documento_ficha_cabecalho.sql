-- Uma folha da ficha-cola por leito: a caixa do leito, a identificação, a alergia e os títulos das seções. Os títulos
-- ficam aqui, e não nas tabelas das seções, para sair também quando a seção não tem linha nenhuma. Dado que falta sai "?".
with pacientes as (
    select preparado.*
    from {{ ref('preparado_pacientes') }} as preparado
    where list_contains(preparado.documentos, 'ficha')
),

quadros as (
    select
        leito,
        string_agg(texto, '  ·  ' order by ordem) filter (where quadro = 'hipotese') as hipoteses,
        string_agg(texto, '  ·  ' order by ordem) filter (where quadro = 'dispositivo') as dispositivos
    from {{ ref('preparado_quadros_da_ficha') }}
    group by leito
),

-- a mesma alergia escrita com e sem maiúscula sai uma vez
alergias as (
    select leito, string_agg(distinct upper(como_escrita), ', ' order by upper(como_escrita)) as escritas
    from {{ ref('preparado_alergias') }}
    group by leito
),

janelas as (
    select
        leito,
        max(rotulo_na_ficha) filter (where parte = 'vitais') as dos_controles,
        max(rotulo_na_ficha) filter (where parte = 'balanco') as do_balanco
    from {{ ref('contas_janela') }}
    group by leito
),

dias_de_exame as (
    select
        leito,
        array_to_string([strftime(dia, '%d/%m') for dia in any_value(dias)], ' => ') as dias,
        bool_or(ultimo_dia_sem_coleta) as ultimo_sem_coleta
    from {{ ref('contas_exames_72h') }}
    group by leito
)

select
    row_number() over (order by pacientes.leito) as ordem,
    pacientes.leito,
    array_to_string([
        case
            when posicao > 1 and lower(palavra) in ('da', 'das', 'de', 'do', 'dos', 'e') then lower(palavra)
            else upper(palavra[1]) || lower(palavra[2:])
        end
        for palavra, posicao in string_split(regexp_replace(trim(pacientes.nome), '\s+', ' ', 'g'), ' ')
    ], ' ') as nome,
    [
        {{ parte("'D' || coalesce(cast(dias.dia_de_uti as varchar), '?') || ' UTI     '", tamanho='rotulo') }},
        {{ parte("'Idade:  '", 'true', tamanho='rotulo') }},
        {{ parte("coalesce(pacientes.idade_anos || ' anos', '?') || '     '", tamanho='rotulo') }},
        {{ parte("'Sexo:  '", 'true', tamanho='rotulo') }},
        {{ parte("case pacientes.sexo when 'M' then 'masculino' when 'F' then 'feminino' else '?' end || '     '",
            tamanho='rotulo') }},
        {{ parte("'Peso:  '", 'true', tamanho='rotulo') }},
        {{ parte("coalesce(" ~ numero_br('pacientes.peso_kg') ~ " || ' kg', '?') || '     '", tamanho='rotulo') }},
        {{ parte("'Altura:  '", 'true', tamanho='rotulo') }},
        {{ parte("coalesce(" ~ numero_br('pacientes.altura_cm') ~ " || ' cm', '?')", tamanho='rotulo') }}
    ] as identificacao,
    [
        {{ parte("'HD:  '", 'true') }},
        {{ parte("coalesce(quadros.hipoteses, '?')", tamanho='rotulo') }}
    ] as hipoteses,
    [
        {{ parte("'Disp.:  '", 'true') }},
        {{ parte("coalesce(quadros.dispositivos, '?')", tamanho='rotulo') }}
    ] as dispositivos,
    coalesce(situacao.situacao, 'sem_registro') <> 'nega' as alergia_em_caixa,
    case
        when alergia_em_caixa then [{{ parte("'ALERGIA:  ' || coalesce(alergias.escritas, '?')", 'true') }}]
        else [{{ parte("'Alergia:  '", 'true') }}, {{ parte("'nega'") }}]
    end as alergia,
    [{{ parte("upper(plantao.turno[1]) || plantao.turno[2:] || '  ·  ' || strftime(plantao.data, '%d/%m/%Y')") }}]
        as turno_e_data,
    struct_pack(
        controles := [{{ parte("'CONTROLES' || coalesce('  ' || janelas.dos_controles, '')", 'true') }}],
        balanco := [{{ parte("'BALANÇO' || coalesce('  ' || janelas.do_balanco, '')", 'true', tamanho='rotulo') }}],
        exames := [{{ parte("'LABORATÓRIO' || coalesce(' ' || dias_de_exame.dias, '')
            || case
                when dias_de_exame.ultimo_sem_coleta then strftime(plantao.exames_ate, ' (%d/%m sem coleta)')
                else ''
            end", 'true') }}],
        prescricao := [{{ parte("'PRESCRIÇÃO' || coalesce(strftime(plantao.data_da_prescricao, '  %d/%m'), '')", 'true') }}],
        infusoes := [{{ parte("'INFUSÕES E TERAPIAS'", 'true', tamanho='rotulo') }}],
        sistemas := [{{ parte("'POR SISTEMAS'", 'true', tamanho='rotulo') }}],
        pendencias := [{{ parte("'PENDÊNCIAS'", 'true') }}],
        exames_de_imagem := [{{ parte("'EXAMES'", 'true') }}],
        anotacoes := [{{ parte("'ANOTAÇÕES / NOVOS EXAMES'", 'true') }}],
        intercorrencias := [{{ parte("'INTERCORRÊNCIAS, CONDUTAS E PASSAGEM'", 'true') }}]
    ) as titulos
from pacientes
cross join {{ ref('preparado_plantao') }} as plantao
left join {{ ref('contas_dias') }} as dias on dias.leito = pacientes.leito
left join {{ ref('preparado_situacao_da_alergia') }} as situacao on situacao.leito = pacientes.leito
left join quadros on quadros.leito = pacientes.leito
left join alergias on alergias.leito = pacientes.leito
left join janelas on janelas.leito = pacientes.leito
left join dias_de_exame on dias_de_exame.leito = pacientes.leito
