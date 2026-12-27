-- Paciente × coleta × analito × amostra, com este plantão e os anteriores do banco: o histórico junta pela
-- chave_paciente, não pelo leito. Exame repetido fica com a liberação mais recente; no empate, ou se alguma das leituras
-- não traz a liberação, com a do plantão mais recente, e só depois com a carga mais recente: refazer um plantão antigo não
-- traz de volta o valor que um seguinte corrigiu. A amostra da máquina de diálise não é do paciente. A coleta fica na hora
-- do laudo, sem fuso; a lida só com a data sai quando há, no mesmo dia, o mesmo exame com o mesmo valor e a hora.
with lidos as (
    select
        *,
        bool_and(liberado_em is not null) over (
            partition by chave_paciente, colhido_em, analito, amostra) as todos_com_liberacao
    from {{ linhas_do_historico('exames_de_laboratorio', 'coletado_em') }}
    where not amostra_da_maquina_de_dialise
),

com_hora as (
    select distinct chave_paciente, cast(colhido_em as date) as dia, analito, {{ valor_comparado('valor') }} as valor
    from lidos
    where length(coletado_em) > 10
)

select
    lidos.chave_paciente,
    lidos.colhido_em as coletado_em,
    length(lidos.coletado_em) > 10 as coleta_com_hora,
    lidos.analito,
    lidos.amostra,
    trim(lidos.valor) as valor,
    lidos.unidade,
    lidos.nome_no_laudo,
    cast(lidos.liberado_em as timestamp) as liberado_em,
    lidos.identificador_do_laudo,
    lidos.chave_plantao as plantao_da_leitura,
    lidos.leito_da_leitura,
    coalesce(regexp_matches(lidos.unidade, escalas.padrao), false) as em_outra_escala
from lidos
left join {{ ref('unidades_em_outra_escala') }} as escalas on escalas.codigo = lidos.analito
where
    length(lidos.coletado_em) > 10
    or not exists (
        select 1
        from com_hora
        where
            com_hora.chave_paciente = lidos.chave_paciente
            and com_hora.dia = cast(lidos.colhido_em as date)
            and com_hora.analito = lidos.analito
            and com_hora.valor = {{ valor_comparado('lidos.valor') }}
    )
qualify row_number() over (
    partition by lidos.chave_paciente, lidos.colhido_em, lidos.analito, lidos.amostra
    order by
        case when lidos.todos_com_liberacao then cast(lidos.liberado_em as timestamp) end desc nulls last,
        lidos.data_do_plantao desc,
        lidos.turno_do_plantao desc,
        lidos.carga desc,
        cast(lidos.liberado_em as timestamp) desc nulls last
) = 1
