select leito, 'L' || leito || ': ficha-cola sem dispositivos (quadros_da_ficha.json, quadro "dispositivo")' as mensagem
from {{ ref('preparado_pacientes') }}
where list_contains(documentos, 'ficha')
    and leito not in (select leito from {{ ref('preparado_quadros_da_ficha') }} where quadro = 'dispositivo')
