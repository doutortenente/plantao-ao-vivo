-- Um laudo por linha, com todos os plantões do banco: o já lido em plantão anterior não se lê de novo. Vale a leitura mais
-- recente dele.
select
    chave_plantao,
    identificador_do_laudo,
    incluido_em,
    pendente
from {{ linhas_da_ultima_carga('laudos_lidos', todos_os_plantoes=true) }}
qualify row_number() over (
    partition by identificador_do_laudo order by cast(_dlt_load_id as double) desc, chave_plantao desc
) = 1
