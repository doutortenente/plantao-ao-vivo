-- Leito × lado × item × hora: uma linha por célula escrita na folha. O lado é o do dicionário (itens_do_balanco): radical
-- de até 3 letras só casa com palavra inteira, e vence o radical mais longo. depois_do_escaneamento: volume anotado para uma
-- hora que ainda não tinha começado quando a folha foi escaneada.
with celulas as (
    select
        *,
        {{ sem_acento('item') }} as item_comparado
    from {{ linhas_da_ultima_carga('balanco_celulas') }}
),

dicionario as (
    select celulas.item_comparado, itens.radical, itens.lado, itens.categoria
    from (select distinct item_comparado from celulas) as celulas
    inner join {{ ref('itens_do_balanco') }} as itens
        on case
            when itens.palavra_inteira
                then list_contains(regexp_extract_all(celulas.item_comparado, '[a-z0-9]+'), itens.radical)
            else contains(celulas.item_comparado, itens.radical)
        end
    qualify row_number() over (
        partition by celulas.item_comparado order by length(itens.radical) desc, itens.lado, itens.radical
    ) = 1
)

select
    celulas.leito,
    coalesce(dicionario.lado, celulas.lado) as lado,
    celulas.lado as lado_lido,
    celulas.item,
    celulas.item_comparado,
    upper(trim(celulas.item)[1]) || trim(celulas.item)[2:] as nome_impresso,
    dicionario.categoria,
    celulas.hora,
    {{ posicao_da_hora('celulas.hora') }} as posicao,
    {{ numero_lido('celulas.valor_ml') }} as valor_ml,
    celulas.valor_ml as texto_lido,
    celulas.valor_ml = '?' as ilegivel,
    coalesce(dicionario.lado <> celulas.lado, false) as reclassificado,
    dicionario.radical is not null as no_dicionario,
    coalesce({{ posicao_da_hora('celulas.hora') }} > pacientes.ultima_posicao_escaneada, false) as depois_do_escaneamento,
    celulas.fonte,
    celulas.pagina
from celulas
left join dicionario on dicionario.item_comparado = celulas.item_comparado
left join {{ ref('preparado_pacientes') }} as pacientes on pacientes.leito = celulas.leito
