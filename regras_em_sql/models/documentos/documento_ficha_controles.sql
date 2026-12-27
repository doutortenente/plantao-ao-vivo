-- Leito × linha da grade de CONTROLES: dois sinais por linha, no lugar que a seed `sinais_vitais` dá a cada um. Dx
-- (glicemia) sai na grade própria, com todos os valores. Valor com flag vai em negrito, e a flag, na caixa.
with celulas as (
    select
        vitais.leito,
        sinais.codigo,
        sinais.linha_na_ficha,
        sinais.coluna_na_ficha,
        [{{ parte('sinais.rotulo', 'true') }}] as rotulo,
        [{{ parte("vitais.texto_do_valor || coalesce(sinais.sufixo_na_ficha, '')", 'len(vitais.flags) > 0') }}] as valor,
        case
            when len(vitais.flags) > 0 then [{{ parte(
                "array_to_string([replace(flag, ' ', '') for flag in vitais.flags], '  ')", 'true', 'true', 'rotulo') }}]
            else []
        end as destaque
    from {{ ref('contas_sinais_vitais') }} as vitais
    inner join {{ ref('sinais_vitais') }} as sinais on sinais.codigo = vitais.codigo
    where vitais.texto_do_valor is not null
        and vitais.leito in (select leito from {{ ref('documento_ficha_cabecalho') }})
)

select
    leito,
    1 as ordem_da_grade,
    linha_na_ficha as ordem,
    'vitais' as grade,
    {% for coluna in [1, 2] -%}
    {% for campo in ['rotulo', 'valor', 'destaque'] -%}
    coalesce(any_value({{ campo }}) filter (where coluna_na_ficha = {{ coluna }}), []) as {{ campo }}_{{ coluna }}
        {{- ',' if not (coluna == 2 and campo == 'destaque') }}
    {% endfor -%}
    {% endfor -%}
from celulas
where codigo <> 'dx'
group by leito, linha_na_ficha
union all
select leito, 2, 1, 'glicemia', rotulo, valor, destaque, [], [], []
from celulas
where codigo = 'dx'
