-- Leito × quadro × ordem: PENDÊNCIAS e EXAMES (imagem e laudos) da coluna 3, com a marca que abre cada linha. Hipóteses e
-- dispositivos saem no cabeçalho.
select
    quadros.leito,
    quadros.quadro,
    quadros.ordem,
    [
        {{ parte("case quadros.quadro when 'pendencia' then '□  ' else '– ' end") }},
        {{ parte(dias_do_antibiotico('quadros.texto', 'plantao.data')) }}
    ] as partes
from {{ ref('preparado_quadros_da_ficha') }} as quadros
cross join {{ ref('preparado_plantao') }} as plantao
where quadros.quadro in ('pendencia', 'exame_de_imagem')
    and quadros.leito in (select leito from {{ ref('documento_ficha_cabecalho') }})
