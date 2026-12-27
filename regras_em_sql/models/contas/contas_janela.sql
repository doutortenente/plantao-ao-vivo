-- Leito × parte ('vitais', 'balanco'): a janela que a folha cobre de verdade, pelas horas escritas nela. Aferição vale
-- na hora; célula do balanço vai da hora dela até a seguinte. Célula ilegível também cobre a hora. Parte sem dado fica
-- com início, fim e rotulo_da_janela nulos.
with horas as (
    select leito, 'vitais' as parte, posicao, posicao as posicao_final
    from {{ ref('preparado_sinais_vitais') }}
    union all
    select leito, 'balanco' as parte, posicao, posicao + 1 as posicao_final
    from {{ ref('preparado_balanco') }}
),

cobertura as (
    select
        pacientes.leito,
        partes.parte,
        strftime(plantao.data, '%d/%m') as dia_do_plantao,
        min(horas.posicao) as inicio,
        max(horas.posicao_final) as fim
    from {{ ref('preparado_pacientes') }} as pacientes
    cross join {{ ref('preparado_plantao') }} as plantao
    cross join (select unnest(['vitais', 'balanco']) as parte) as partes
    left join horas
        on horas.leito = pacientes.leito
        and horas.parte = partes.parte
        and horas.posicao between plantao.primeira_posicao_pedida and plantao.ultima_posicao_pedida
    group by all
),

janelas as (
    select
        *,
        coalesce(
            inicio <= {{ parametro('posicao_maxima_do_inicio_de_24h') }}
            and fim >= {{ parametro('posicao_minima_do_fim_de_24h') }},
        false) as completa,
        {{ hora_da_posicao('inicio') }} || ' - ' || {{ hora_da_posicao('fim') }} || ' h' as horas_cobertas
    from cobertura
),

janelas_da_ficha as (
    select *, case when completa then '07 - 05 h' else horas_cobertas end as horas_na_ficha
    from janelas
)

select
    leito,
    parte,
    inicio,
    fim,
    completa,
    case when completa then '24 h' else horas_cobertas end as rotulo_da_janela,
    case
        when parte = 'vitais' and completa then dia_do_plantao || '  ·  ' || horas_na_ficha
        when parte = 'vitais' then coalesce(horas_na_ficha, dia_do_plantao)
        -- balanço sem célula nenhuma sai com a janela dos vitais
        else coalesce(horas_na_ficha, max(horas_na_ficha) over (partition by leito))
    end as rotulo_na_ficha
from janelas_da_ficha
