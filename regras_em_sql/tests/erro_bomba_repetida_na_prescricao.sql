-- a ficha já escreve a bomba, com a dose, na linha DVA, SEDAÇÃO ou BNM
select
    itens.leito,
    itens.ordem,
    'L' || itens.leito || ': a prescrição repete ' || bombas.droga || ' de bombas_de_infusao em "' || itens.nome
        || '": tire o item da prescrição' as mensagem
from {{ ref('preparado_prescricao') }} as itens
inner join {{ ref('preparado_bombas') }} as bombas
    on bombas.leito = itens.leito
    and list_contains(itens.farmacos, bombas.droga)
where itens.situacao = 'em_uso'
    and itens.rotulo in ('dva', 'sedacao', 'bnm')
