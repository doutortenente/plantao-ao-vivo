-- Leitura (primeira; segunda, às cegas) × leito × arquivo × coluna × hora × minuto: cada valor transcrito da folha de
-- controle, para comparar as duas. Vale o que está escrito: sem os zeros à direita ("36,0" = "36"), e a coluna sem acento nem
-- pontuação. Droga com mais de uma coluna na folha leva a coluna junto.
{% for leitura, prefixo in [('primeira', ''), ('segunda', 'segunda_leitura_')] -%}
select '{{ leitura }}' as leitura, leito, 'sinais_vitais' as arquivo, coluna, hora,
    coalesce(minuto, 0) as minuto, {{ sem_zeros('valor') }} as valor
from (
    unpivot {{ linhas_da_ultima_carga(prefixo ~ 'sinais_vitais') }}
    on pas, pad, pam, fc, fr, spo2, tax, dx
    into name coluna value valor
)
union all
select
    '{{ leitura }}', leito, 'balanco_celulas', lado || ' ' || {{ so_palavras('item') }}, hora, 0,
    {{ sem_zeros('valor_ml') }}
from {{ linhas_da_ultima_carga(prefixo ~ 'balanco_celulas') }}
union all
select '{{ leitura }}', leito, 'rodape_do_balanco', coluna, null, 0, {{ sem_zeros('valor') }}
from (
    unpivot {{ linhas_da_ultima_carga(prefixo ~ 'rodape_do_balanco') }}
    on ganhos_ml, perdas_ml, diurese_ml, bh_ml
    into name coluna value valor
)
union all
select
    '{{ leitura }}', leito, 'vazoes_das_bombas',
    {{ so_palavras('droga') }} || coalesce(' ' || {{ so_palavras('coluna') }}, ''), hora, 0, {{ sem_zeros('ml_por_hora') }}
from {{ linhas_da_ultima_carga(prefixo ~ 'vazoes_das_bombas') }}
{{ 'union all' if not loop.last }}
{% endfor %}
