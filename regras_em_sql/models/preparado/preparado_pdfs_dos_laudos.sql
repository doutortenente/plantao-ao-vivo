-- Um laudo por linha, com a última resposta do Banco de Resultados aberta: o PDF, ou nulo se o site não devolveu PDF.
-- A resposta é o PDF em base64, às vezes dentro de um texto JSON; todo PDF em base64 começa por "JVBERi0".
with respostas as (
    select id_doc, resposta_do_site
    from {{ linhas_do_site('pdfs_dos_laudos', ['id_doc', 'resposta_do_site']) }}
    qualify row_number() over (partition by id_doc order by cast(_dlt_load_id as double) desc) = 1
),

em_base64 as (
    select
        id_doc,
        regexp_replace(coalesce(try_cast(resposta_do_site as json) ->> '$', resposta_do_site), '\s+', '', 'g') as texto
    from respostas
)

select id_doc, case when starts_with(texto, 'JVBERi0') then try(from_base64(texto)) end as pdf
from em_base64
