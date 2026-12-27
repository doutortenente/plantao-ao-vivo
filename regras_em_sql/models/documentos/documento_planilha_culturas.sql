-- As células do bloco CULTURAS, uma linha em branco depois do último exame. Cada coluna do bloco ocupa várias da aba, e a
-- altura da linha é calculada porque o Excel não ajusta sozinho a de célula mesclada.
with colunas as (
    select
        titulo,
        largura,
        coalesce(sum(colunas_ocupadas) over (
            order by ordem rows between unbounded preceding and 1 preceding), 0) as coluna,
        sum(colunas_ocupadas) over (order by ordem) - 1 as ultima_coluna
    from {{ ref('colunas_da_planilha') }}
    where aba = 'culturas'
),

inicios as (
    select abas.aba, abas.leito, max(exames.linha) + 2 as linha
    from {{ ref('documento_planilha_abas') }} as abas
    inner join {{ ref('documento_planilha_exames') }} as exames on exames.aba = abas.aba
    group by abas.aba, abas.leito
),

culturas as (
    select
        inicios.aba,
        inicios.linha + 1 + row_number() over (
            partition by inicios.aba
            order by culturas.coletado_em, culturas.exame, culturas.liberado_em, culturas.resultado
        ) as linha,
        map {
            'Coleta': {{ dia_e_hora('culturas.coletado_em', 'culturas.coleta_com_hora') }},
            -- o laudo pode não dizer quando foi liberado: a célula fica vazia
            'Liberado': coalesce({{ dia_e_hora('culturas.liberado_em', 'culturas.liberacao_com_hora') }}, ''),
            'Exame': culturas.exame,
            'Resultado': culturas.resultado
        } as textos
    from {{ ref('preparado_culturas') }} as culturas
    inner join inicios on inicios.leito = culturas.leito
),

-- quantas linhas de texto cada célula gasta, com 15% de folga para a palavra que não cabe e desce inteira
celulas_da_cultura as (
    select
        culturas.aba,
        culturas.linha,
        colunas.coluna,
        colunas.ultima_coluna,
        culturas.textos[colunas.titulo] as texto,
        coalesce(list_sum([
            greatest(1, ceil(length(pedaco) * 1.15 / colunas.largura))
            for pedaco in string_split(culturas.textos[colunas.titulo], chr(10))
        ]), 1) as linhas_de_texto
    from culturas cross join colunas
),

celulas as (
    select aba, linha, 0 as coluna, 0 as ultima_coluna, 'CULTURAS' as texto, 'titulo_do_bloco' as elemento, null as altura
    from inicios
    union all
    select inicios.aba, inicios.linha + 1, 0, 0, 'sem registro', 'texto', null
    from inicios
    where inicios.aba not in (select aba from culturas)
    union all
    select inicios.aba, inicios.linha + 1, colunas.coluna, colunas.ultima_coluna, colunas.titulo, 'cabecalho_das_culturas', null
    from inicios cross join colunas
    where inicios.aba in (select aba from culturas)
    union all
    select
        aba,
        linha,
        coluna,
        ultima_coluna,
        texto,
        'cultura',
        -- 409 pontos é o máximo do Excel
        least(409, formatos.altura * max(linhas_de_texto) over (partition by aba, linha))
    from celulas_da_cultura
    cross join {{ ref('formato_da_planilha') }} as formatos
    where formatos.elemento = 'cultura'
)

select
    aba,
    linha,
    cast(coluna as bigint) as coluna,
    cast(ultima_coluna as bigint) as ultima_coluna,
    texto,
    cast(null as double) as numero,
    elemento,
    cast(null as varchar) as cor_do_fundo,
    cast(null as varchar) as formato_do_numero,
    cast(altura as double) as altura
from celulas
