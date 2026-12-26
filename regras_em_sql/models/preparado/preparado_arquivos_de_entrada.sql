-- Um arquivo de inputs/ por linha, com as páginas contadas e o tipo dado pelo leitor (nulo se ele não classificou).
-- O que está em inputs/laudos/ é laudo sem precisar de linha.
with tipos as (
    select arquivo, min(tipo) as tipo
    from {{ linhas_da_ultima_carga('arquivos_da_entrada') }}
    group by arquivo
)

select
    arquivos.arquivo,
    arquivos.paginas,
    coalesce(tipos.tipo, case when starts_with(arquivos.arquivo, 'laudos/') then 'laudo' end) as tipo
from {{ linhas_da_ultima_carga('arquivos_de_entrada') }} as arquivos
left join tipos on tipos.arquivo = arquivos.arquivo
