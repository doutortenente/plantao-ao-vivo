-- Leito × lado × item: a soma das células que se leem, na janela pedida. Item fora do dicionário soma no lado em que
-- está na folha (decisão do Claude, docs/reescrita-plano.md, decisão 23). Item sem nenhuma célula legível: soma nula.
select
    balanco.leito,
    balanco.lado,
    balanco.item,
    balanco.nome_impresso,
    coalesce(balanco.categoria, 'outros') as categoria,
    balanco.no_dicionario,
    sum(balanco.valor_ml) as soma_ml,
    count(*) filter (where balanco.ilegivel) as ilegiveis,
    min(balanco.posicao) as menor_posicao,
    max(balanco.posicao) as maior_posicao
from {{ ref('preparado_balanco') }} as balanco
inner join {{ ref('preparado_plantao') }} as plantao
    on balanco.posicao between plantao.primeira_posicao_pedida and plantao.ultima_posicao_pedida
group by all
