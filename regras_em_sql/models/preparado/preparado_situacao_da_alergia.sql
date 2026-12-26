-- Uma linha por paciente, mesmo sem nenhuma fonte de alergia. "tem" vence "nega", que vence "sem_registro".
with por_leito as (
    select
        leito,
        bool_or(situacao = 'tem') as alguma_tem,
        bool_or(situacao = 'nega') as alguma_nega,
        list(struct_pack(fonte := fonte, situacao := situacao) order by fonte, situacao) as situacao_por_fonte
    from {{ linhas_da_ultima_carga('situacoes_da_alergia') }}
    group by leito
)

select
    pacientes.leito,
    case
        when por_leito.alguma_tem or exists (
            select 1 from {{ ref('preparado_alergias') }} as alergias where alergias.leito = pacientes.leito
        ) then 'tem'
        when por_leito.alguma_nega then 'nega'
        else 'sem_registro'
    end as situacao,
    coalesce(por_leito.situacao_por_fonte, []) as situacao_por_fonte
from {{ ref('preparado_pacientes') }} as pacientes
left join por_leito on por_leito.leito = pacientes.leito
