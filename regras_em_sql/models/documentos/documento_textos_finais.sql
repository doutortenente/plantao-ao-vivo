-- Todo parágrafo com texto dos três documentos Word, uma linha por parágrafo (na ficha, por linha da grade). É onde o texto
-- proibido é procurado e de onde sai a evolução registrada como entregue.
{%- set titulos_da_ficha = [
    'controles', 'balanco', 'exames', 'prescricao', 'infusoes', 'sistemas', 'pendencias', 'exames_de_imagem', 'anotacoes',
    'intercorrencias',
] %}
with evolucao as (
    select leito, 0 as ordem_da_secao, 'cabecalho' as secao, unnest([1, 2]) as ordem, unnest([titulo, subtitulo]) as texto
    from {{ ref('documento_evolucao_cabecalho') }}
    union all
    select distinct leito, ordem_da_secao, secao, 0, titulo_da_secao
    from {{ ref('documento_evolucao_linhas') }}
    union all
    select leito, ordem_da_secao, secao, ordem, texto
    from {{ ref('documento_evolucao_linhas') }}
),

admissao as (
    select
        leito, 0 as ordem_da_secao, 'cabecalho' as secao, unnest([1, 2, 3]) as ordem,
        unnest([linha_1, linha_2, abertura]) as texto
    from {{ ref('documento_admissao_cabecalho') }}
    union all
    select distinct leito, ordem_do_bloco, bloco, 0, titulo_do_bloco
    from {{ ref('documento_admissao_linhas') }}
    union all
    select leito, ordem_do_bloco, bloco, ordem, texto
    from {{ ref('documento_admissao_linhas') }}
),

ficha as (
    select
        leito, 0 as ordem_da_secao, 'cabecalho' as secao, unnest([1, 2, 3, 4, 5, 6]) as ordem,
        unnest([
            nome, {{ texto_das_partes('identificacao') }}, {{ texto_das_partes('hipoteses') }},
            {{ texto_das_partes('dispositivos') }}, {{ texto_das_partes('alergia') }}, {{ texto_das_partes('turno_e_data') }}
        ]) as texto
    from {{ ref('documento_ficha_cabecalho') }}
    union all
    select
        leito, 1, 'titulos', unnest(range(1, {{ titulos_da_ficha | length + 1 }})),
        unnest([{% for titulo in titulos_da_ficha %}{{ texto_das_partes('titulos.' ~ titulo) }}{{ ', ' if not loop.last }}{% endfor %}])
    from {{ ref('documento_ficha_cabecalho') }}
    union all
    select
        leito, 2, 'controles', row_number() over (partition by leito order by ordem_da_grade, ordem),
        {{ juntar([
            texto_das_partes('rotulo_1'), texto_das_partes('valor_1'), texto_das_partes('destaque_1'),
            texto_das_partes('rotulo_2'), texto_das_partes('valor_2'), texto_das_partes('destaque_2'),
        ], ' ') }}
    from {{ ref('documento_ficha_controles') }}
    union all
    select
        leito, 3, 'balanco', ordem,
        {{ juntar([
            texto_das_partes('rotulo_1'), texto_das_partes('valor_1'),
            texto_das_partes('rotulo_2'), texto_das_partes('valor_2'),
        ], ' ') }}
    from {{ ref('documento_ficha_balanco') }}
    union all
    select leito, 4, 'exames', ordem, {{ texto_das_partes('partes') }}
    from {{ ref('documento_ficha_exames') }}
    union all
    select
        leito, 5, 'prescricao',
        row_number() over (partition by leito order by bloco, ordem_do_rotulo, se_necessario_na_direita, ordem),
        {{ texto_das_partes('partes') }}
    from {{ ref('documento_ficha_prescricao') }}
    union all
    select leito, 6, 'quadros', row_number() over (partition by leito order by quadro, ordem), {{ texto_das_partes('partes') }}
    from {{ ref('documento_ficha_quadros') }}
),

todos as (
    select 1 as ordem_do_documento, 'evolucao' as documento, * from evolucao
    union all
    select 2, 'ficha', * from ficha
    union all
    select 3, 'admissao', * from admissao
)

select *
from todos
where texto <> ''
