-- Cockcroft-Gault com o peso informado e a creatinina atual da evolução, em ml/min. Nulo em diálise (não serve para
-- ajustar dose) e sem peso, idade, sexo ou creatinina em número.
with creatininas as (
    select leito, {{ decimal_do_texto('atual') }} as atual, {{ decimal_do_texto('anterior') }} as anterior
    from {{ ref('contas_exames_da_evolucao') }}
    where analito = 'creatinina'
),

calculados as (
    select
        paciente.leito,
        creatininas.atual,
        creatininas.anterior,
        case
            when not paciente.em_dialise then
                cast((140 - paciente.idade_anos) * paciente.peso_kg as double) / (72 * nullif(creatininas.atual, 0))
                * case paciente.sexo when 'M' then 1 when 'F' then {{ parametro('fator_feminino_do_clearance') }} end
        end as clearance
    from {{ ref('contas_paciente') }} as paciente
    left join creatininas on creatininas.leito = paciente.leito
)

select
    leito,
    cast(round_even(clearance, 0) as integer) as clearance,
    coalesce(clearance is not null and atual > anterior, false) as creatinina_subindo
from calculados
