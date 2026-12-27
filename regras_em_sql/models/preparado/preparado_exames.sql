-- Paciente × coleta × analito × amostra, com este plantão e os anteriores do banco: o histórico junta pela
-- chave_paciente, não pelo leito. Exame repetido fica com a liberação mais recente; no empate, ou se alguma das leituras
-- não traz a liberação, com a carga mais recente. A amostra da máquina de diálise não é do paciente. A coleta fica na
-- hora do laudo, sem fuso.
with lidos as (
    select
        *,
        bool_and(liberado_em is not null) over (
            partition by chave_paciente, colhido_em, analito, amostra) as todos_com_liberacao
    from {{ linhas_do_historico('exames_de_laboratorio', 'coletado_em') }}
    where not amostra_da_maquina_de_dialise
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
qualify row_number() over (
    partition by lidos.chave_paciente, lidos.colhido_em, lidos.analito, lidos.amostra
    order by
        case when lidos.todos_com_liberacao then cast(lidos.liberado_em as timestamp) end desc nulls last,
        lidos.carga desc,
        cast(lidos.liberado_em as timestamp) desc nulls last
) = 1
