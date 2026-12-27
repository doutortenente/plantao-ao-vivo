-- O que `plantao registrar-entrega` grava em bruto.textos_entregues: os alertas e a evolução da última rodada que saiu
-- conferida. Só existe se essa rodada veio depois da última carga da leitura; senão o texto daqui não é o do arquivo.
with rodada as (
    select coalesce(max(gerados.versao) filter (where gerados.documento = 'evolucao'), max(gerados.versao)) as versao
    from {{ source('bruto', 'documentos_gerados') }} as gerados
    inner join {{ source('bruto', 'plantoes') }} as carregado on carregado.chave_plantao = gerados.chave_plantao
    where
        gerados.chave_plantao = '{{ var("chave_plantao") }}'
        and cast(gerados._dlt_load_id as double) > cast(carregado._dlt_load_id as double)
),

textos as (
    select 'alerta' as tipo, leito, cast(null as varchar) as secao, texto
    from {{ ref('regras_alertas_novos') }}
    union all
    select 'evolucao', leito, secao, texto
    from {{ ref('documento_textos_finais') }}
    where documento = 'evolucao'
)

select '{{ var("chave_plantao") }}' as chave_plantao, rodada.versao, textos.*
from textos
cross join rodada
where rodada.versao is not null
