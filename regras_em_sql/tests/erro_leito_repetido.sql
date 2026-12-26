select leito, 'L' || leito || ': leito repetido em pacientes.json' as mensagem
from {{ ref('preparado_pacientes') }}
group by leito
having count(*) > 1
