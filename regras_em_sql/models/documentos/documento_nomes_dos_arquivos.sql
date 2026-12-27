-- Documento × leito (só a admissão tem leito) × extensão: o nome do arquivo a gravar, com a versão que ainda não existe.
-- A versão é contada por documento, na lista da pasta de saída: nada com esse nome → sem sufixo; senão, uma a mais que
-- a maior ("-v2", "-v3"). Word e PDF da ficha saem com a mesma versão.
with plantao as (
    select turno, strftime(data, '%d-%m-%y') || '-uti' || unidade as inicio
    from {{ ref('preparado_plantao') }}
),

pacientes as (
    select leito, unnest(documentos) as documento
    from {{ ref('preparado_pacientes') }}
),

documentos as (
    select distinct
        1 as ordem,
        documento,
        cast(null as varchar) as leito,
        inicio || '-evolucoes-' || turno as base,
        ['docx'] as extensoes
    from pacientes cross join plantao
    where documento = 'evolucao'
    union all
    select distinct 2, documento, null, inicio || '-ficha-cola-' || turno, ['docx', 'pdf']
    from pacientes cross join plantao
    where documento = 'ficha'
    union all
    select 3, documento, leito, inicio || '-admissao-leito' || leito, ['docx']
    from pacientes cross join plantao
    where documento = 'admissao'
    union all
    select 4, 'planilha', null, inicio || '-exames-internacao', ['xlsx']
    from plantao
    union all
    select 5, 'mensagem', null, 'mensagem', ['md']
    from plantao
),

versoes as (
    select
        documentos.ordem,
        documentos.documento,
        documentos.leito,
        documentos.base,
        documentos.extensoes,
        coalesce(max(
            case
                when arquivos.arquivo is not null
                    then coalesce(try_cast(regexp_extract(arquivos.arquivo, '-v(\d+)\.[a-z]+$', 1) as integer), 1)
            end), 0) + 1 as versao
    from documentos
    left join {{ linhas_da_ultima_carga('arquivos_na_pasta_de_saida') }} as arquivos
        on regexp_full_match(arquivos.arquivo, documentos.base || '(-v\d+)?\.(docx|pdf|xlsx|md)')
    group by all
),

por_extensao as (
    select ordem, documento, leito, base, versao, unnest(extensoes) as extensao
    from versoes
)

select
    ordem,
    documento,
    leito,
    extensao,
    versao,
    base || case when versao > 1 then '-v' || versao else '' end || '.' || extensao as nome
from por_extensao
