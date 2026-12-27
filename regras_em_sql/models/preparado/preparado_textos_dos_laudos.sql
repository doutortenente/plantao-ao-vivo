-- Plantão × laudo: o texto de todas as páginas do PDF de inputs/laudos/. escaneado: nenhuma página tem letra nem número, então
-- o valor transcrito não se confere contra o texto, e o laudo precisa da segunda leitura.
select
    chave_plantao,
    identificador_do_laudo,
    string_agg(texto, ' ' order by pagina) as texto,
    not bool_or(regexp_matches(texto, '[[:alnum:]]')) as escaneado
from {{ linhas_da_ultima_carga('textos_dos_laudos', todos_os_plantoes=true) }}
group by chave_plantao, identificador_do_laudo
