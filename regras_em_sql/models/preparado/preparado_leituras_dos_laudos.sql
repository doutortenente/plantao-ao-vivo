-- Leitura (primeira; segunda, às cegas) × leito × coleta × coluna: cada valor transcrito do laudo escaneado, para comparar
-- as duas. Da primeira só entra o laudo que a segunda também leu (o mesmo identificador ou, sem ele, a mesma coleta): o que
-- veio do site com texto não se lê duas vezes. "14.300" e "14300" são o mesmo número, e "4,10" e "4,1" também.
with lidos as (
    {% for leitura, prefixo in [('primeira', ''), ('segunda', 'segunda_leitura_')] -%}
    select
        '{{ leitura }}' as leitura,
        leito,
        identificador_do_laudo,
        coletado_em,
        analito || case when amostra > 1 then ', amostra ' || amostra else '' end
            || case when amostra_da_maquina_de_dialise then ', máquina de diálise' else '' end as coluna,
        {{ valor_comparado('valor') }} as valor
    from {{ linhas_da_ultima_carga(prefixo ~ 'exames_de_laboratorio') }}
    {{ 'union all' if not loop.last }}
    {% endfor %}
)

select
    lidos.leitura,
    lidos.leito,
    {{ dia_e_hora('cast(lidos.coletado_em as timestamp)', 'length(lidos.coletado_em) > 10') }} as coleta,
    lidos.coluna,
    lidos.valor
from lidos
where exists (
    select 1
    from lidos as da_segunda
    where
        da_segunda.leitura = 'segunda'
        and da_segunda.leito = lidos.leito
        and coalesce(
            da_segunda.identificador_do_laudo = lidos.identificador_do_laudo, da_segunda.coletado_em = lidos.coletado_em)
)
