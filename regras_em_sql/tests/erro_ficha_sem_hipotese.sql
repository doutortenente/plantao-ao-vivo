select leito, 'L' || leito || ': ficha-cola sem hipótese diagnóstica (quadros_da_ficha.json, quadro "hipotese")' as mensagem
from {{ ref('preparado_pacientes') }}
where list_contains(documentos, 'ficha')
    and leito not in (select leito from {{ ref('preparado_quadros_da_ficha') }} where quadro = 'hipotese')
