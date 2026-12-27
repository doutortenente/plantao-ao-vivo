-- Leito × analito: a série de 72 h da ficha, "a => b => c", um valor por dia (a última coleta do dia). Os dias são os que
-- têm coleta de algum exame da ficha; dia sem este exame sai "—", para a série ficar alinhada às datas do título.
with do_dia as (
    select
        pacientes.leito,
        exames.analito,
        analitos.rotulo_na_ficha as rotulo,
        analitos.ordem_na_ficha as ordem,
        analitos.sufixo_na_ficha as sufixo,
        cast(exames.coletado_em as date) as dia,
        cast(plantao.exames_ate as date) as ultimo_dia,
        case
            when analitos.divisor_na_ficha is not null and {{ decimal_do_texto("ltrim(exames.valor, '<>≥≤ ')") }} is not null
                then regexp_extract(exames.valor, '^[<>≥≤]?') || cast(round_even(
                    {{ decimal_do_texto("ltrim(exames.valor, '<>≥≤ ')") }} / analitos.divisor_na_ficha, 0) as bigint)
            else exames.valor
        end as valor,
        analitos.casas_minimas_na_ficha,
        analitos.decimal_obrigatorio,
        analitos.casas_fixas_na_ficha
    from {{ ref('preparado_exames') }} as exames
    inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.chave_paciente = exames.chave_paciente
    inner join {{ ref('analitos') }} as analitos on analitos.codigo = exames.analito
    cross join {{ ref('preparado_plantao') }} as plantao
    where
        analitos.rotulo_na_ficha is not null
        and not exames.em_outra_escala
        and exames.coletado_em <= plantao.exames_ate
        and date_diff('day', cast(exames.coletado_em as date), cast(plantao.exames_ate as date))
            < {{ parametro('dias_da_serie_da_ficha') }}
    -- duas amostras na mesma hora: a de liberação mais recente e, no empate, a primeira
    qualify row_number() over (
        partition by pacientes.leito, exames.analito, cast(exames.coletado_em as date)
        order by exames.coletado_em desc, exames.liberado_em desc nulls last, exames.amostra
    ) = 1
),

dias_do_leito as (
    select leito, list(distinct dia order by dia) as dias, max(dia) < max(ultimo_dia) as ultimo_dia_sem_coleta
    from do_dia
    group by leito
),

valores as (
    select
        leito,
        analito,
        rotulo,
        ordem,
        sufixo,
        map_from_entries(list((
            dia, {{ valor_de_exame('valor', 'casas_minimas_na_ficha', 'decimal_obrigatorio', 'casas_fixas_na_ficha') }}
        ))) as valor_do_dia
    from do_dia
    group by leito, analito, rotulo, ordem, sufixo
)

select
    valores.leito,
    valores.analito,
    valores.rotulo,
    valores.ordem,
    array_to_string([coalesce(valores.valor_do_dia[dia], '—') for dia in dias_do_leito.dias], ' => ')
    || coalesce(valores.sufixo, '') as serie,
    dias_do_leito.dias,
    dias_do_leito.ultimo_dia_sem_coleta
from valores
inner join dias_do_leito on dias_do_leito.leito = valores.leito
