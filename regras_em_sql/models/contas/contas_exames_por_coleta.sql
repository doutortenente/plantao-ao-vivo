-- Leito × coleta × analito, até o corte (exames_ate): de cada coleta, uma amostra só. A gasometria sai inteira da mesma
-- amostra, e segmentados e bastões, da do LEUCO: valores de duas amostras não formam um exame. Duas amostras na mesma
-- hora: a que tem o exame principal (pH, LEUCO), depois a de liberação mais recente, depois a primeira.
with exames as (
    select
        pacientes.leito,
        case
            when analitos.e_da_gasometria then 'gasometria'
            when lidos.analito in ('segmentados_pct', 'bastoes_pct') then 'leucocitos'
            else lidos.analito
        end as coleta_de,
        lidos.coletado_em,
        lidos.coleta_com_hora,
        lidos.amostra,
        lidos.analito,
        lidos.valor,
        lidos.liberado_em
    from {{ ref('preparado_exames') }} as lidos
    inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.chave_paciente = lidos.chave_paciente
    inner join {{ ref('analitos') }} as analitos on analitos.codigo = lidos.analito
    cross join {{ ref('preparado_plantao') }} as plantao
    where
        lidos.coletado_em <= plantao.exames_ate
        and not lidos.em_outra_escala
),

escolhidas as (
    select leito, coleta_de, coletado_em, amostra
    from exames
    group by leito, coleta_de, coletado_em, amostra
    qualify row_number() over (
        partition by leito, coleta_de, coletado_em
        order by bool_or(analito in ('gaso_ph', coleta_de)) desc, max(liberado_em) desc nulls last, amostra
    ) = 1
)

select exames.* exclude (liberado_em)
from exames
semi join escolhidas using (leito, coleta_de, coletado_em, amostra)
