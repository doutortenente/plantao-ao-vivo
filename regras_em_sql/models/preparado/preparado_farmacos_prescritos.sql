-- Leito × origem × item × fármaco: a única fonte dos alertas de segurança. Junta a prescrição e as bombas. `item` é a
-- ordem da prescrição ou "bomba-<droga>"; `classe` é nula para fármaco fora da seed farmacos.
with prescritos as (
    select
        leito,
        'prescricao' as origem,
        cast(ordem as varchar) as item,
        nome,
        unnest(list_distinct(farmacos)) as farmaco,
        situacao,
        tipo
    from {{ ref('preparado_prescricao') }}
    union all
    select
        leito,
        'bomba' as origem,
        'bomba-' || droga as item,
        nome_na_prescricao as nome,
        droga as farmaco,
        'em_uso' as situacao,
        'medicamento' as tipo
    from {{ ref('preparado_bombas') }}
)

select prescritos.*, farmacos.classe
from prescritos
left join {{ ref('farmacos') }} as farmacos on farmacos.farmaco = prescritos.farmaco
