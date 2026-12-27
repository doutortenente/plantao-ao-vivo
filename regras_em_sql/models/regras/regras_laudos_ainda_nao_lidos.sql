-- Laudo do paciente que é preciso abrir: nunca lido em plantão nenhum; ou com inclusão ou pendência diferente da que foi
-- lida; ou lido sem dar nenhum valor nem cultura.
with com_resultado as (
    select identificador_do_laudo from {{ linhas_da_ultima_carga('exames_de_laboratorio', todos_os_plantoes=true) }}
    union
    select identificador_do_laudo from {{ linhas_da_ultima_carga('culturas', todos_os_plantoes=true) }}
)

select
    '{{ var("chave_plantao") }}' as chave_plantao,
    laudos.leito,
    laudos.id_doc,
    laudos.coletado_em,
    laudos.incluido_em,
    laudos.pendente
from {{ ref('preparado_laudos_do_site') }} as laudos
left join {{ ref('preparado_laudos_lidos') }} as lidos on lidos.identificador_do_laudo = laudos.id_doc
where
    laudos.e_do_paciente
    and (
        lidos.identificador_do_laudo is null
        or try_cast(lidos.incluido_em as timestamp) is distinct from laudos.incluido_em
        or coalesce(lidos.pendente, false) <> laudos.pendente
        or not exists (select 1 from com_resultado where com_resultado.identificador_do_laudo = laudos.id_doc)
    )
