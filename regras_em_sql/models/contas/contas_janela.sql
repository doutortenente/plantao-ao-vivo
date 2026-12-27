-- Leito × parte ('vitais', 'balanco'): a janela que a folha cobre de verdade, pelas horas escritas nela. Aferição vale
-- na hora; célula do balanço vai da hora dela até a seguinte. Célula ilegível também cobre a hora. Parte sem dado fica
-- com início, fim e rotulo_da_janela nulos.
-- Buraco: trecho sem nada escrito no meio da janela, tão longo quanto o menor período em que o débito já define KDIGO
-- (degraus_do_kdigo). Com buraco não são 24 h, e o rótulo traz os trechos ("07 - 09 h e 04 - 07 h").
with horas as (
    select leito, 'vitais' as parte, posicao, posicao as posicao_final
    from {{ ref('preparado_sinais_vitais') }}
    union
    select leito, 'balanco' as parte, posicao, posicao + 1 as posicao_final
    from {{ ref('preparado_balanco') }}
),

pedidas as (
    select
        horas.*,
        coalesce(
            horas.posicao - lag(horas.posicao_final) over (partition by horas.leito, horas.parte order by horas.posicao)
                >= (select min(horas_minimas) from {{ ref('degraus_do_kdigo') }}),
        false) as depois_de_buraco
    from horas
    inner join {{ ref('preparado_plantao') }} as plantao
        on horas.posicao between plantao.primeira_posicao_pedida and plantao.ultima_posicao_pedida
),

numeradas as (
    select *, count_if(depois_de_buraco) over (partition by leito, parte order by posicao) as trecho
    from pedidas
),

trechos as (
    select
        leito,
        parte,
        min(posicao) as inicio,
        max(posicao_final) as fim,
        lag(max(posicao_final)) over (partition by leito, parte order by trecho) as fim_do_anterior
    from numeradas
    group by leito, parte, trecho
),

cobertura as (
    select
        pacientes.leito,
        partes.parte,
        strftime(plantao.data, '%d/%m') as dia_do_plantao,
        min(trechos.inicio) as inicio,
        max(trechos.fim) as fim,
        string_agg(
            {{ hora_da_posicao('trechos.inicio') }}
                || case when trechos.fim > trechos.inicio then ' - ' || {{ hora_da_posicao('trechos.fim') }} else '' end || ' h',
            ' e ' order by trechos.inicio) as horas_cobertas,
        string_agg(
            'das ' || {{ hora_da_posicao('trechos.fim_do_anterior') }} || ' às ' || {{ hora_da_posicao('trechos.inicio') }}
                || ' h', ', ' order by trechos.inicio) as buracos
    from {{ ref('preparado_pacientes') }} as pacientes
    cross join {{ ref('preparado_plantao') }} as plantao
    cross join (select unnest(['vitais', 'balanco']) as parte) as partes
    left join trechos on trechos.leito = pacientes.leito and trechos.parte = partes.parte
    group by pacientes.leito, partes.parte, plantao.data
),

pontas as (
    select
        *,
        coalesce(
            inicio <= {{ parametro('posicao_maxima_do_inicio_de_24h') }}
            and fim >= {{ parametro('posicao_minima_do_fim_de_24h') }},
        false) as de_ponta_a_ponta
    from cobertura
),

janelas as (
    select
        *,
        de_ponta_a_ponta and buracos is null as completa,
        case when completa then '07 - 05 h' else horas_cobertas end as horas_na_ficha
    from pontas
)

select
    leito,
    parte,
    inicio,
    fim,
    de_ponta_a_ponta,
    buracos,
    completa,
    case when completa then '24 h' else horas_cobertas end as rotulo_da_janela,
    case
        when parte = 'vitais' and completa then dia_do_plantao || '  ·  ' || horas_na_ficha
        when parte = 'vitais' then coalesce(horas_na_ficha, dia_do_plantao)
        -- balanço sem célula nenhuma sai com a janela dos vitais
        else coalesce(horas_na_ficha, max(horas_na_ficha) over (partition by leito))
    end as rotulo_na_ficha
from janelas
