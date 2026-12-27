-- O que as outras contas perguntam do paciente. Suporte próprio (VM, VNI e CNAF) sai em linha própria, não junto da SpO2.
with em_dialise as (
    select leito from {{ ref('preparado_balanco') }} where categoria = 'dialise'
    union
    select leito from {{ ref('preparado_prescricao') }} where tipo = 'dialise' and situacao = 'em_uso'
)

select
    pacientes.leito,
    pacientes.chave_paciente,
    pacientes.idade_anos,
    pacientes.sexo,
    pacientes.peso_kg,
    pacientes.altura_cm,
    coalesce(pacientes.tipo_de_suporte = 'vm', false) as em_vm,
    coalesce(pacientes.tipo_de_suporte in ('vm', 'vni', 'cnaf'), false) as em_suporte_proprio,
    em_dialise.leito is not null as em_dialise,
    pacientes.peso_kg / power(pacientes.altura_cm / 100, 2) as imc
from {{ ref('preparado_pacientes') }} as pacientes
left join em_dialise on em_dialise.leito = pacientes.leito
