-- Leito × analito: o exame que a evolução imprime. Vale a última coleta até o corte (exames_ate), se colhida nas 36 h
-- antes dele; a anterior é a coleta de antes, de qualquer idade. A gasometria sai inteira de uma coleta só, a mais
-- recente; segmentados e bastões, só da coleta do LEUCO.
with coletas as (
    select
        pacientes.leito,
        exames.analito,
        case
            when analitos.e_da_gasometria then 'gasometria'
            when exames.analito in ('segmentados_pct', 'bastoes_pct') then 'leucocitos'
            else exames.analito
        end as coleta_de,
        exames.coletado_em,
        exames.coleta_com_hora,
        {{ valor_de_exame('exames.valor', 'analitos.casas_minimas_na_evolucao', 'analitos.decimal_obrigatorio') }} as valor,
        analitos.em_serie,
        analitos.unidade_na_evolucao,
        plantao.exames_ate
    from {{ ref('preparado_exames') }} as exames
    inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.chave_paciente = exames.chave_paciente
    inner join {{ ref('analitos') }} as analitos on analitos.codigo = exames.analito
    cross join {{ ref('preparado_plantao') }} as plantao
    where
        exames.coletado_em <= plantao.exames_ate
        and not exames.em_outra_escala
    -- duas amostras na mesma hora: a de liberação mais recente e, no empate, a primeira
    qualify row_number() over (
        partition by pacientes.leito, exames.analito, exames.coletado_em
        order by exames.liberado_em desc nulls last, exames.amostra
    ) = 1
),

com_a_anterior as (
    select
        *,
        lag(valor) over (partition by leito, analito order by coletado_em) as anterior,
        max(coletado_em) filter (where analito not in ('segmentados_pct', 'bastoes_pct'))
            over (partition by leito, coleta_de) as ultima_coleta
    from coletas
),

atuais as (
    select
        *,
        max(valor) filter (where analito = 'segmentados_pct') over (partition by leito) as segmentados,
        max(valor) filter (where analito = 'bastoes_pct') over (partition by leito) as bastoes
    from com_a_anterior
    where
        coletado_em = ultima_coleta
        and coletado_em >= exames_ate - to_hours(cast({{ parametro('horas_do_exame_atual') }} as integer))
)

select
    leito,
    analito,
    valor as atual,
    anterior,
    coletado_em,
    coleta_com_hora,
    case when em_serie and anterior is not null then anterior || ' => ' else '' end
    || valor
    || coalesce(' ' || unidade_na_evolucao, '')
    || case
        when analito = 'leucocitos' and segmentados is not null and bastoes is not null
            then ' (seg ' || segmentados || ' % / bast ' || bastoes || ' %)'
        else ''
    end as texto_da_serie
from atuais
