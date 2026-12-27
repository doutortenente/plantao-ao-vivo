select
    leito,
    ordem,
    'L' || leito || ': "' || nome || '" com rótulo "' || rotulo || '" fora de rotulos_da_prescricao' as mensagem
from {{ ref('preparado_prescricao') }}
where rotulo not in (select codigo from {{ ref('rotulos_da_prescricao') }})
