-- Leito × analito: o exame que a evolução imprime. Vale a última coleta até o corte (exames_ate), se colhida nas 36 h
-- antes dele; a anterior é a coleta de antes, de qualquer idade. A gasometria sai inteira de uma coleta só, a mais
-- recente; segmentados e bastões, só da coleta do LEUCO.
with coletas as (
    select
        exames.leito,
        exames.analito,
        exames.coleta_de,
        exames.coletado_em,
        exames.coleta_com_hora,
        {{ valor_de_exame('exames.valor', 'analitos.casas_minimas_na_evolucao', 'analitos.decimal_obrigatorio') }} as valor,
        analitos.em_serie,
        analitos.unidade_na_evolucao,
        plantao.exames_ate
    from {{ ref('contas_exames_por_coleta') }} as exames
    inner join {{ ref('analitos') }} as analitos on analitos.codigo = exames.analito
    cross join {{ ref('preparado_plantao') }} as plantao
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
            then ' (seg ' || segmentados || '% / bast ' || bastoes || '%)'
        else ''
    end as texto_da_serie
from atuais
