select leito, 'L' || leito || ': a fonte diz que tem alergia e alergias.json não diz a quê' as mensagem
from {{ ref('preparado_situacao_da_alergia') }}
where situacao = 'tem'
    and leito not in (select leito from {{ ref('preparado_alergias') }})
