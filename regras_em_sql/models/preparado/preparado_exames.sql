-- Paciente × coleta × analito × amostra, com este plantão e os anteriores do banco (refazer um plantão antigo não traz o
-- que só se soube depois): o histórico junta pela chave_paciente, não pelo leito. Exame repetido fica com a liberação mais recente e, no empate, com a carga mais recente. A amostra da
-- máquina de diálise não é do paciente. A coleta fica na hora do laudo, sem fuso.
with lidos as (
    select
        pacientes.chave_paciente,
        cast(exames.coletado_em as timestamp) as coletado_em,
        length(exames.coletado_em) > 10 as coleta_com_hora,
        exames.analito,
        exames.amostra,
        trim(exames.valor) as valor,
        exames.unidade,
        exames.nome_no_laudo,
        cast(exames.liberado_em as timestamp) as liberado_em,
        exames.identificador_do_laudo,
        exames.chave_plantao as plantao_da_leitura,
        exames.leito as leito_da_leitura,
        cast(exames._dlt_load_id as double) as carga
    from {{ linhas_da_ultima_carga('exames_de_laboratorio', todos_os_plantoes=true) }} as exames
    inner join {{ ref('preparado_todos_os_pacientes') }} as pacientes
        on pacientes.chave_plantao = exames.chave_plantao
        and pacientes.leito = exames.leito
    where
        not exames.amostra_da_maquina_de_dialise
        -- a chave começa pela data, e "diurno" vem antes de "noturno"
        and exames.chave_plantao <= '{{ var("chave_plantao") }}'
    qualify row_number() over (
        partition by pacientes.chave_paciente, cast(exames.coletado_em as timestamp), exames.analito, exames.amostra
        order by cast(exames.liberado_em as timestamp) desc nulls last, carga desc, exames.chave_plantao desc
    ) = 1
)

select
    lidos.* exclude (carga),
    coalesce(regexp_matches(lidos.unidade, escalas.padrao), false) as em_outra_escala
from lidos
left join {{ ref('unidades_em_outra_escala') }} as escalas on escalas.codigo = lidos.analito
