-- Dia de UTI: o da admissão é o D1. Sem data de admissão ou fora do plausível (depois do plantão, mais de 365), nulo.
-- internado_desde: a mais antiga das duas datas, porque o atendimento pode ser reaberto no meio da internação.
with contados as (
    select
        pacientes.leito,
        least(pacientes.internado_em, pacientes.admitido_na_uti_em) as internado_desde,
        date_diff('day', pacientes.admitido_na_uti_em, plantao.data) + 1 as dia
    from {{ ref('preparado_pacientes') }} as pacientes
    cross join {{ ref('preparado_plantao') }} as plantao
)

select
    leito,
    case when dia between 1 and {{ parametro('dias_maximos_de_uti') }} then dia end as dia_de_uti,
    internado_desde
from contados
