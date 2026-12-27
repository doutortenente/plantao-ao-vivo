-- Leitura (primeira; segunda, às cegas) × leito × arquivo × coleta × coluna: o que as duas transcreveram do laudo escaneado,
-- para comparar: o valor e a unidade de cada exame, o resultado de cada cultura e cada exame pendente. Da primeira só entra o
-- laudo que a segunda também leu: o mesmo identificador, em qualquer dos três arquivos, ou, sem ele, a mesma coleta no mesmo
-- arquivo. O que veio do site com texto não se lê duas vezes. "14.300" e "14300" são o mesmo número, e "4,10" e "4,1" também.
with lidos as (
    {% for leitura, prefixo in [('primeira', ''), ('segunda', 'segunda_leitura_')] -%}
    select
        '{{ leitura }}' as leitura,
        leito,
        'exames_de_laboratorio' as arquivo,
        identificador_do_laudo,
        coletado_em,
        coluna || transcrito.o_que as coluna,
        transcrito.escrito as valor
    from (
        select
            leito,
            identificador_do_laudo,
            coletado_em,
            analito || case when amostra > 1 then ', amostra ' || amostra else '' end
                || case when amostra_da_maquina_de_dialise then ', máquina de diálise' else '' end as coluna,
            unnest([
                struct_pack(o_que := '', escrito := {{ valor_comparado('valor') }}),
                struct_pack(o_que := ', unidade', escrito := {{ unidade_comparada('unidade') }})
            ]) as transcrito
        from {{ linhas_da_ultima_carga(prefixo ~ 'exames_de_laboratorio') }}
    )
    where transcrito.escrito is not null
    union all
    select '{{ leitura }}', leito, 'culturas', identificador_do_laudo, coletado_em, {{ so_palavras('exame') }},
        {{ resultado_comparado('resultado') }}
    from {{ linhas_da_ultima_carga(prefixo ~ 'culturas') }}
    union all
    -- "UREIA, HEMOGRAMA (x2)" → "ureia" e "hemograma": a ordem da lista não conta
    select '{{ leitura }}', leito, 'exames_pendentes', identificador_do_laudo, solicitado_em, 'exames',
        {{ so_palavras('exame') }}
    from (
        select *, unnest(string_split(regexp_replace(exames, '\([^)]*\)', '', 'g'), ',')) as exame
        from {{ linhas_da_ultima_carga(prefixo ~ 'exames_pendentes') }}
    )
    where {{ so_palavras('exame') }} <> ''
    {{ 'union all' if not loop.last }}
    {% endfor %}
)

select
    lidos.leitura,
    lidos.leito,
    lidos.arquivo,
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
            da_segunda.identificador_do_laudo = lidos.identificador_do_laudo,
            da_segunda.coletado_em = lidos.coletado_em and da_segunda.arquivo = lidos.arquivo)
)
