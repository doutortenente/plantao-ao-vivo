-- As células da aba de cada paciente até o último exame: título, nota, cabeçalho e, por grupo, um exame por linha e uma
-- coleta por coluna, com todas as coletas da internação (o corte exames_ate não vale aqui). Linha e coluna contam do zero.
-- Duas amostras na mesma hora são duas colunas de mesmo título: cada gasometria fica com o seu tipo, A ou V.
with abas as (
    select abas.aba, abas.titulo, abas.nota, pacientes.chave_paciente
    from {{ ref('documento_planilha_abas') }} as abas
    inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.leito = abas.leito
),

lidos as (
    select
        abas.aba,
        exames.* exclude (chave_paciente, valor),
        {{ valor_de_exame('exames.valor', 'null') }} as valor,
        case when not exames.em_outra_escala then {{ decimal_do_texto('exames.valor') }} end as numero
    from {{ ref('preparado_exames') }} as exames
    inner join abas on abas.chave_paciente = exames.chave_paciente
    where exames.analito <> 'gaso_tipo'
),

valores as (
    select
        aba,
        coletado_em,
        coleta_com_hora,
        amostra,
        analito,
        nome_no_laudo,
        unidade,
        numero,
        -- o que não é número sai como texto; em outra escala, com a unidade do laudo, para não ser lido na da coluna B
        case when numero is null then valor || case when em_outra_escala then ' ' || unidade else '' end end as texto,
        'celula' as elemento,
        -- as casas são as do laudo: "22,0" é o número 22 e aparece 22,0
        case
            when numero is not null
                then '#,##0' || coalesce('.' || nullif(repeat('0', length(split_part(valor, ',', 2))), ''), '')
        end as formato_do_numero
    from lidos
    union all
    select
        aba,
        coletado_em,
        coleta_com_hora,
        amostra,
        'gaso_tipo',
        null,
        null,
        null,
        case when po2 > {{ parametro('po2_que_separa_arterial') }} then 'A' else 'V' end,
        case when po2 > {{ parametro('po2_que_separa_arterial') }} then 'gaso_arterial' else 'gaso_venosa' end,
        null
    from (
        select *, {{ decimal_do_texto("ltrim(valor, '<>≥≤ ')") }} as po2 from lidos where analito = 'gaso_po2'
    )
    where po2 is not null
),

coletas as (
    select
        aba,
        coletado_em,
        amostra,
        bool_or(coleta_com_hora) as com_hora,
        1 + row_number() over (partition by aba order by coletado_em, amostra) as coluna
    from valores
    group by aba, coletado_em, amostra
),

-- 0 e 1 são o nome e a unidade do exame; quem não tem coleta fica só com elas
colunas as (
    select abas.aba, unnest(range(0, 2 + count(coletas.coluna))) as coluna
    from abas
    left join coletas on coletas.aba = abas.aba
    group by abas.aba
),

-- exame fora da tabela de analitos também sai, em OUTROS, com o nome e a unidade do laudo
exames_da_aba as (
    select aba, analito, min(nome_no_laudo) as nome_no_laudo, min(unidade) as unidade
    from (
        select aba, analito, nome_no_laudo, unidade from valores
        union all
        select abas.aba, analitos.codigo, null, null
        from abas cross join {{ ref('analitos') }} as analitos
        where analitos.sempre_na_planilha
    )
    group by aba, analito
),

-- a linha 4 é a do primeiro grupo; cada grupo gasta uma linha com o nome dele
linhas as (
    select
        exames_da_aba.aba,
        exames_da_aba.analito,
        coalesce(analitos.nome_na_planilha, exames_da_aba.nome_no_laudo, exames_da_aba.analito) as nome,
        case when analitos.codigo is null then exames_da_aba.unidade else analitos.unidade_na_planilha end as unidade,
        grupos.grupo,
        grupos.cor_do_titulo,
        grupos.cor_da_faixa,
        3 + dense_rank() over (partition by exames_da_aba.aba order by grupos.ordem)
        + row_number() over (
            partition by exames_da_aba.aba
            order by grupos.ordem, analitos.ordem_na_planilha nulls last, exames_da_aba.analito
        ) as linha
    from exames_da_aba
    left join {{ ref('analitos') }} as analitos on analitos.codigo = exames_da_aba.analito
    inner join {{ ref('grupos_de_exames') }} as grupos on grupos.grupo = coalesce(analitos.grupo, 'OUTROS')
),

grupos_da_aba as (
    select aba, grupo, cor_do_titulo, min(linha) - 1 as linha
    from linhas
    group by aba, grupo, cor_do_titulo
),

cabecalho as (
    select abas.aba, colunas_da_planilha.ordem - 1 as coluna, colunas_da_planilha.titulo
    from abas cross join {{ ref('colunas_da_planilha') }} as colunas_da_planilha
    where colunas_da_planilha.aba = 'paciente' and colunas_da_planilha.titulo <> 'coleta'
    union all
    select aba, coluna, {{ dia_e_hora('coletado_em', 'com_hora', separador='chr(10)') }}
    from coletas
),

celulas as (
    -- a faixa do título tem pelo menos as 8 colunas da do Resumo, para o nome caber
    select
        abas.aba,
        0 as linha,
        faixa.coluna,
        case when faixa.coluna = 0 then abas.titulo end as texto,
        null as numero,
        'titulo' as elemento,
        null as cor_do_fundo,
        null as formato_do_numero
    from abas
    inner join (
        select aba, unnest(range(0, greatest(8, max(coluna) + 1))) as coluna from colunas group by aba
    ) as faixa on faixa.aba = abas.aba
    union all
    select aba, 1, 0, nota, null, 'nota', null, null from abas
    union all
    select aba, 3, coluna, titulo, null, 'cabecalho', null, null from cabecalho
    union all
    select
        grupos_da_aba.aba,
        grupos_da_aba.linha,
        colunas.coluna,
        case when colunas.coluna = 0 then grupos_da_aba.grupo end,
        null,
        'secao',
        grupos_da_aba.cor_do_titulo,
        null
    from grupos_da_aba
    inner join colunas on colunas.aba = grupos_da_aba.aba
    union all
    select
        linhas.aba,
        linhas.linha,
        colunas.coluna,
        case colunas.coluna when 0 then linhas.nome when 1 then linhas.unidade else valores.texto end,
        valores.numero,
        case colunas.coluna when 0 then 'exame' when 1 then 'unidade' else coalesce(valores.elemento, 'celula') end,
        linhas.cor_da_faixa,
        valores.formato_do_numero
    from linhas
    inner join colunas on colunas.aba = linhas.aba
    left join coletas on coletas.aba = linhas.aba and coletas.coluna = colunas.coluna
    left join valores
        on valores.aba = linhas.aba
        and valores.analito = linhas.analito
        and valores.coletado_em = coletas.coletado_em
        and valores.amostra = coletas.amostra
)

select
    celulas.aba,
    celulas.linha,
    celulas.coluna,
    celulas.coluna as ultima_coluna,
    celulas.texto,
    cast(celulas.numero as double) as numero,
    celulas.elemento,
    celulas.cor_do_fundo,
    celulas.formato_do_numero,
    cast(case when celulas.coluna = 0 then formatos.altura end as double) as altura
from celulas
inner join {{ ref('formato_da_planilha') }} as formatos on formatos.elemento = celulas.elemento
