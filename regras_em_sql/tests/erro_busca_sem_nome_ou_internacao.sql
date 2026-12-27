{{ config(tags=['antes_de_buscar']) }}
-- Só barra `plantao buscar-laudos`: a pesquisa é pelo nome, e sem o nome completo ou a data de internação não há como separar
-- os laudos do paciente dos de um homônimo ou de outra internação.
select
    leito,
    'L' || leito || ': sem '
    || concat_ws(' e sem ',
        case when nome not like '% %' then 'nome completo' end,
        case when internado_em is null then 'data de internação' end)
    || ' em pacientes.json; a busca no Banco de Resultados precisa dos dois' as mensagem
from {{ ref('regras_pacientes_a_pesquisar_no_site') }}
where nome not like '% %' or internado_em is null
