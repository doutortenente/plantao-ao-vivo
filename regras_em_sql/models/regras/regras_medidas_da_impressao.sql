-- Leito × medida × trecho: a diurese, o débito urinário ("DU") e o BH que a Impressão cita com número, ao lado do que o balanço
-- calcula. O texto é do leitor; a conta é do banco. diverge: o citado não é o calculado arredondado às casas que o texto
-- usa. Numa série ("310 => 350 ml") vale o último. Meta, alvo e valor de outro dia não são citação. O volume em litros vira
-- ml em citado, e escala (1000) diz que o texto está em litros.
{% set medidas = 'diurese|debito urinario|du|bh|balanco hidrico' -%}
{% set decimal_em_litros = "regexp_replace(" ~ sem_acento('texto') ~ ", '(\\d)\\.(\\d{3}\\s*(l|litros?)\\b)', '\\1,\\2', 'g')" -%}
with trechos as (
    -- "1.450 ml" vira "1450 ml"; "9.8 L" e "1.250 L", "9,8 L" e "1,250 L"; "ml/kg/hr", "ml/kg/h". A meta sai, e cada trecho
    -- começa na medida
    select
        leito,
        unnest(regexp_split_to_array(regexp_replace(regexp_replace(regexp_replace(
            {{ numeros_com_virgula(decimal_em_litros) }},
            'ml\s*/\s*kg\s*/\s*(h|hrs?|horas?)\b', 'ml/kg/h', 'g'),
            '\b(meta|alvo)( \w+)? ({{ medidas }})\b', '', 'g'),
            '\b({{ medidas }})\b', '|\1', 'g'), '\|')) as trecho
    from {{ ref('preparado_textos_da_evolucao') }}
    where secao = 'impressao'
),

lidos as (
    select
        leito,
        regexp_extract(
            trecho,
            '^({{ medidas }})([^0-9,)<>≥≤]{0,30}?)'
            || '(?:[+-]?\s*\d+(?:,\d+)?\s*(?:ml/kg/h|ml|litros?|l)?\s*=>\s*)*([+–−-]?)\s*(\d+(?:,\d+)?)'
            || '\s*(ml/kg/h|ml|litros?|l)\b(\s*/\s*(?:kg|min|h|hrs?|horas?)\b)?(?:\s*\((\d+(?:,\d+)?)\s*ml/kg/h)?',
            ['medida', 'entre', 'sinal', 'numero', 'unidade', 'por_tempo', 'debito']) as achado
    from trechos
),

citados as (
    select
        leito,
        case
            when achado.medida in ('bh', 'balanco hidrico') then 'BH'
            when achado.unidade = 'ml/kg/h' then 'Débito urinário'
            else 'Diurese'
        end as medida,
        achado.numero as escrito,
        case when starts_with(achado.unidade, 'l') then 1000 else 1 end as escala,
        achado.sinal in ('-', '–', '−') or contains(achado.entre, 'negativ') as negativo
    from lidos
    where
        achado.numero <> ''
        and achado.por_tempo = ''  -- "2 L/min" é o fluxo do cateter; "100 ml/h" e "5 ml/kg" não são o volume da janela
        and (achado.medida not in ('bh', 'balanco hidrico') or achado.unidade <> 'ml/kg/h')
        and not regexp_matches(achado.entre, 'meta|alvo|ontem|anterior|previ|acumulad')
    union all
    select leito, 'Débito urinário', achado.debito, 1, false
    from lidos
    where achado.debito <> '' and achado.medida not in ('bh', 'balanco hidrico')
),

comparados as (
    select
        citados.leito,
        citados.medida,
        {{ decimal_do_texto('citados.escrito') }} * citados.escala * case when citados.negativo then -1 else 1 end as citado,
        length(split_part(citados.escrito, ',', 2)) as casas,
        citados.escala,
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
    coalesce(abs(calculado - citado) > 0.5 * escala / power(10, casas), true) as diverge
from comparados
