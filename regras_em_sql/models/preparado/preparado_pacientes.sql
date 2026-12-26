-- Um paciente por leito do plantão em foco.
select *
from {{ ref('preparado_todos_os_pacientes') }}
where chave_plantao = '{{ var("chave_plantao") }}'
