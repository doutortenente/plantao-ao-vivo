-- fora do dicionário o item ficaria fora da conta e o BH sairia errado
select distinct leito, item, 'L' || leito || ': ''' || item || ''' fora do dicionário — NÃO somado' as mensagem
from {{ ref('preparado_balanco') }}
where not no_dicionario
