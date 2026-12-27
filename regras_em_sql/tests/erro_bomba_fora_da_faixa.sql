-- ampola e volume ilegíveis também barram: sem eles não há concentração. Vazão ilegível é aviso. O conteúdo da ampola só
-- fica vazio quando a prescrição não o traz, e aí vale o da seed; ilegível ou zero, barra (validar.py l.240-242).
with bombas as (
    select
        lidas.*,
        lidas.ampolas * coalesce(lidas.mililitros_por_ampola, drogas.ml_por_ampola) as ml_das_ampolas
    from {{ ref('preparado_bombas') }} as lidas
    left join {{ ref('drogas_em_bomba') }} as drogas on drogas.droga = lidas.droga
),

valores as (
    select leito, droga, 'ampolas' as grandeza, 'ampolas' as campo, ampolas as valor, ampolas_lidas as texto_lido
    from bombas
    union all
    select leito, droga, 'ml', 'volume da bolsa', coalesce(diluente_ml, volume_final_ml), volume_lido
    from bombas
    union all
    select leito, droga, 'ml_por_hora', 'vazão das ' || hora || ' h', ml_por_hora, texto_lido
    from {{ ref('preparado_vazoes') }}
    where not ilegivel
),

conteudo_da_ampola as (
    select leito, droga, 'miligramas' as campo, miligramas_por_ampola as valor, miligramas_por_ampola_lidos as texto_lido
    from bombas
    union all
    select leito, droga, 'mililitros', mililitros_por_ampola, mililitros_por_ampola_lidos
    from bombas
)

select
    valores.leito,
    valores.droga,
    'L' || valores.leito || ': ' || valores.droga || ', ' || valores.campo || ' tem de ser número de '
        || {{ numero_br('faixas.minimo') }} || ' a ' || {{ numero_br('faixas.maximo') }}
        || ' (veio "' || valores.texto_lido || '")' as mensagem
from valores
inner join {{ ref('faixas_plausiveis') }} as faixas
    on faixas.grandeza = valores.grandeza
    and faixas.efeito = 'erro'
where valores.valor is null or valores.valor not between faixas.minimo and faixas.maximo
union all
select
    leito,
    droga,
    'L' || leito || ': ' || droga || ', volume final (' || {{ numero_br('volume_final_ml') }}
        || ' ml) menor que o das ampolas (' || {{ numero_br('ml_das_ampolas') }} || ' ml)' as mensagem
from bombas
where volume_final_ml > 0 and volume_final_ml < ml_das_ampolas
union all
select
    leito,
    droga,
    'L' || leito || ': ' || droga || ', ' || campo || ' por ampola tem de ser número maior que 0 (veio "' || texto_lido
        || '"); fica vazio só quando a prescrição não traz' as mensagem
from conteudo_da_ampola
where texto_lido is not null and coalesce(valor, 0) <= 0
