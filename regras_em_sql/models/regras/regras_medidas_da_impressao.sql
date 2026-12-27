-- Leito × medida × trecho: a diurese, o débito urinário e o BH que a Impressão cita com número, ao lado do que o balanço
-- calcula. O texto é do leitor; a conta é do banco. diverge: o citado não é o calculado arredondado às casas que o texto
-- usa. Numa série ("300 => 400 ml") vale o último. Meta, alvo e valor de outro dia não são citação.
with trechos as (
    -- "1.600" vira "1600", a meta sai, e cada trecho começa na medida
    select
        leito,
        unnest(regexp_split_to_array(regexp_replace(regexp_replace(
            regexp_replace({{ sem_acento('texto') }}, '(\d)\.(\d{3})\b', '\1\2', 'g'),
            '\b(meta|alvo)( \w+)? (diurese|bh|balanco hidrico)\b', '', 'g'),
            '\b(diurese|bh|balanco hidrico)\b', '|\1', 'g'), '\|')) as trecho
    from {{ ref('preparado_textos_da_evolucao') }}
    where secao = 'impressao'
),

lidos as (
    select
        leito,
        regexp_extract(
            trecho,
            '^(diurese|bh|balanco hidrico)([^0-9,)<>≥≤]{0,30}?)(?:[+-]?\s*\d+(?:,\d+)?\s*=>\s*)*([+–−-]?)\s*(\d+(?:,\d+)?)'
            || '\s*(ml/kg/h|ml)\b(?:\s*\((\d+(?:,\d+)?)\s*ml/kg/h)?',
            ['medida', 'entre', 'sinal', 'numero', 'unidade', 'debito']) as achado
    from trechos
),

citados as (
    select
        leito,
        case
            when achado.medida <> 'diurese' then 'BH'
            when achado.unidade = 'ml' then 'Diurese'
            else 'Débito urinário'
        end as medida,
        achado.numero as escrito,
        achado.sinal in ('-', '–', '−') or contains(achado.entre, 'negativ') as negativo
    from lidos
    where
        achado.numero <> ''
        and (achado.medida = 'diurese' or achado.unidade = 'ml')
        and not regexp_matches(achado.entre, 'meta|alvo|ontem|anterior|previ|acumulad')
    union all
    select leito, 'Débito urinário', achado.debito, false
    from lidos
    where achado.debito <> '' and achado.medida = 'diurese'
),

comparados as (
    select
        citados.leito,
        citados.medida,
        {{ decimal_do_texto('citados.escrito') }} * case when citados.negativo then -1 else 1 end as citado,
        length(split_part(citados.escrito, ',', 2)) as casas,
        case citados.medida
            when 'BH' then balanco.bh
            when 'Diurese' then balanco.diurese
            else debito.debito
        end as calculado
    from citados
    left join {{ ref('contas_balanco') }} as balanco on balanco.leito = citados.leito
    left join {{ ref('contas_debito_urinario') }} as debito on debito.leito = citados.leito
)

select distinct
    *,
    coalesce(abs(calculado - citado) > 0.5 / power(10, casas), true) as diverge
from comparados
