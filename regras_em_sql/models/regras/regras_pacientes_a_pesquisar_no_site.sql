-- Leito × pedido de busca no Banco de Resultados: o nome sem acento e em maiúsculas, como o fluxo antigo mandava, e a data
-- desde quando buscar, que é a mais antiga entre a internação e a UTI.
select pacientes.leito, {{ nome_comparado('pacientes.nome') }} as nome, dias.internado_desde as internado_em
from {{ ref('preparado_pacientes') }} as pacientes
left join {{ ref('contas_dias') }} as dias on dias.leito = pacientes.leito
