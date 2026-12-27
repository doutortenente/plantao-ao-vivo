-- Paciente do plantão em foco × leitura dele que conta aqui: a deste plantão e as dos anteriores, por data e turno
-- (refazer um plantão antigo não traz o que só se soube depois). `leito` é o de agora. vale_desde: a leitura feita com
-- outro número de atendimento pode ser de outra internação, e dela só conta o que foi colhido depois da entrada nesta. Sem a
-- data da internação e sem a da UTI não se sabe quando ela começou, e dessa leitura nada conta.
select
    pacientes.leito,
    pacientes.chave_paciente,
    leituras.chave_plantao,
    leituras.leito as leito_da_leitura,
    leituras.data_do_plantao,
    leituras.turno_do_plantao,
    case
        when leituras.numero_de_atendimento is distinct from pacientes.numero_de_atendimento
            then coalesce(least(pacientes.internado_em, pacientes.admitido_na_uti_em), 'infinity')
    end as vale_desde
from {{ ref('preparado_pacientes') }} as pacientes
cross join {{ ref('preparado_plantao') }} as plantao
inner join {{ ref('preparado_todos_os_pacientes') }} as leituras
    on leituras.chave_paciente = pacientes.chave_paciente
    and (leituras.data_do_plantao, leituras.turno_do_plantao) <= (plantao.data, plantao.turno)
