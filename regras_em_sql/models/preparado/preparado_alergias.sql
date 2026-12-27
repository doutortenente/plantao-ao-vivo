-- Leito × alergia escrita (a mesma escrita em duas fontes é uma linha). `classes` são as classes de fármaco que a
-- alergia cobre: a dos fármacos dela, pela seed farmacos, e as marcadas pelo leitor, agrupadas por classes_de_alergia.
with lidas as (
    select
        leito,
        {{ sem_acento('como_escrita') }} as escrita,
        como_escrita,
        fonte,
        [{{ sem_acento('item') }} for item in coalesce(cast(farmacos as varchar[]), [])] as farmacos,
        [{{ sem_acento('item') }} for item in coalesce(cast(classes as varchar[]), [])] as classes
    from {{ linhas_da_ultima_carga('alergias') }}
),

termos as (
    select lidas.leito, lidas.escrita, farmacos.classe as termo
    from lidas
    cross join unnest(lidas.farmacos) as da_alergia (farmaco)
    inner join {{ ref('farmacos') }} as farmacos on farmacos.farmaco = da_alergia.farmaco
    union
    select leito, escrita, unnest(classes) as termo
    from lidas
),

classes_cobertas as (
    select termos.leito, termos.escrita, list(distinct grupos.classe order by grupos.classe) as classes
    from termos
    inner join {{ ref('classes_de_alergia') }} as grupos on grupos.termo = termos.termo
    group by termos.leito, termos.escrita
)

select
    lidas.leito,
    min_by(lidas.como_escrita, lidas.fonte) as como_escrita,
    list(distinct lidas.fonte order by lidas.fonte) as fontes,
    list_sort(list_distinct(flatten(list(lidas.farmacos)))) as farmacos,
    coalesce(any_value(classes_cobertas.classes), []) as classes
from lidas
left join classes_cobertas
    on classes_cobertas.leito = lidas.leito
    and classes_cobertas.escrita = lidas.escrita
group by lidas.leito, lidas.escrita
