select leito, 'L' || leito || ': ficha-cola sem nenhum item em prescricao.json' as mensagem
from {{ ref('preparado_pacientes') }}
where list_contains(documentos, 'ficha')
    and leito not in (select leito from {{ ref('preparado_prescricao') }})
