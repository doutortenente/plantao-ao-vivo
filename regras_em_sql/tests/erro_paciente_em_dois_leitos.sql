-- Cada leito sairia com os exames dos dois. A ligação pode vir de outro plantão, por isso a mensagem diz onde procurar.
select
    chave_paciente,
    string_agg('L' || leito, ' e ' order by leito) || ': o mesmo paciente em mais de um leito. Atendimento ou prontuário '
        || 'repetido em pacientes.json, neste plantão ou em um anterior que liga os dois' as mensagem
from {{ ref('preparado_pacientes') }}
group by chave_paciente
having count(distinct leito) > 1
