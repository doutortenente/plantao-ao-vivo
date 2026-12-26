select
    numero_de_atendimento,
    'atendimento ' || numero_de_atendimento || ' em mais de um leito: '
        || string_agg('L' || leito, ', ' order by leito) as mensagem
from {{ ref('preparado_pacientes') }}
where numero_de_atendimento is not null
group by numero_de_atendimento
having count(distinct leito) > 1
