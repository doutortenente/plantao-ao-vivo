{{ config(materialized='view') }}
-- Leito × laudo que falta ler e que o site devolveu em PDF. `plantao buscar-laudos` grava o PDF em inputs/laudos/<id_doc>.pdf
-- e as outras colunas em laudos.json, trocando a lista anterior.
select
    laudos.leito,
    laudos.id_doc,
    strftime(laudos.coletado_em, '%Y-%m-%d %H:%M') as coletado_em,
    cast(laudos.incluido_em as varchar) as incluido_em,
    laudos.pendente,
    pdfs.pdf
from {{ ref('regras_laudos_ainda_nao_lidos') }} as laudos
inner join {{ ref('preparado_pdfs_dos_laudos') }} as pdfs on pdfs.id_doc = laudos.id_doc
where pdfs.pdf is not null
