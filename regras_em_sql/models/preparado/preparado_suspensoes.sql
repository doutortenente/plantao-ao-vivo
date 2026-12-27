-- O que o plano da evolução anterior mandou suspender, sem condição.
select leito, {{ sem_acento('farmaco') }} as farmaco, trecho, fonte, pagina
from {{ linhas_da_ultima_carga('suspensoes_do_plano_anterior') }}
