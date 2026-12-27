-- vale também para a vazão: com o nome da marca ("Encrise"), ela não acharia a bomba e a dose sairia sem vazão
with lidas as (
    select leito, droga, 'bombas_de_infusao' as arquivo from {{ ref('preparado_bombas') }}
    union
    select leito, droga, 'vazoes_das_bombas' as arquivo from {{ ref('preparado_vazoes_da_folha') }}
)

select
    leito,
    droga,
    'L' || leito || ': "' || droga || '" em ' || arquivo || '.json está fora da tabela de drogas em bomba ('
        || (select string_agg(droga, ', ' order by droga) from {{ ref('drogas_em_bomba') }})
        || '): use o genérico; se não está na tabela, a droga vai na prescrição' as mensagem
from lidas
where droga not in (select droga from {{ ref('drogas_em_bomba') }})
