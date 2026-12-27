-- CR, K e MG saem sempre com casa decimal ("1,0"). Lê a linha pronta: pega o valor que chegou sem ela ao documento.
with valores as (
    select leito, unnest(regexp_extract_all(texto, '\b(?:CR|K|MG): [^|]+')) as exame
    from {{ ref('documento_evolucao_linhas') }}
    where secao = 'laboratorio'
)

select
    leito,
    exame,
    'L' || leito || ': "' || trim(exame) || '" sem a casa decimal: CR, K e MG saem com ao menos uma' as mensagem
from valores
where len([numero for numero in regexp_extract_all(exame, '\d+(?:,\d+)?') if not contains(numero, ',')]) > 0
