-- Texto proibido no Word (seed `textos_proibidos`), procurado no texto pronto, antes de gravar qualquer arquivo.
select
    textos.documento,
    textos.leito,
    textos.secao,
    textos.texto,
    'L' || textos.leito || ', ' || textos.documento || ', ' || textos.secao || ': "'
    || trim(regexp_extract(textos.texto, proibidos.padrao)) || '": ' || proibidos.motivo as mensagem
from {{ ref('documento_textos_finais') }} as textos
inner join {{ ref('textos_proibidos') }} as proibidos
    on proibidos.onde in ('tudo', textos.documento)
    and regexp_matches(textos.texto, proibidos.padrao)
where proibidos.efeito = 'erro'
