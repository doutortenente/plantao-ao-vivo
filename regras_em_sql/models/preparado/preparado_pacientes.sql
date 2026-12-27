-- Um paciente por leito do plantão em foco. ultima_posicao_escaneada: a última hora da folha que já tinha começado quando
-- ela foi escaneada (21:22 → a das 21 h); nula, não se sabe.
select
    pacientes.* exclude (data_do_plantao, turno_do_plantao),
    date_sub('hour', plantao.data_da_folha + interval 7 hours, pacientes.folha_escaneada_em) as ultima_posicao_escaneada
from {{ ref('preparado_todos_os_pacientes') }} as pacientes
inner join {{ ref('preparado_plantao') }} as plantao on plantao.chave_plantao = pacientes.chave_plantao
