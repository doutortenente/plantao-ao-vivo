-- Leito × pedido de busca no Banco de Resultados, com os nomes das colunas de site_de_exames.pacientes_pesquisados: o nome sem
-- acento e em maiúsculas, como o fluxo antigo mandava, e a data desde quando buscar, em texto (AAAA-MM-DD), que é a mais
-- antiga entre a internação e a UTI.
select
    '{{ var("chave_plantao") }}' as chave_plantao,
    pacientes.leito,
    {{ nome_comparado('pacientes.nome') }} as nome,
    cast(dias.internado_desde as varchar) as internado_em
from {{ ref('preparado_pacientes') }} as pacientes
left join {{ ref('contas_dias') }} as dias on dias.leito = pacientes.leito
