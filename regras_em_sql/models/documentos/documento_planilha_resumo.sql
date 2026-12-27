-- As células da aba Resumo: título, nota, cabeçalho e uma linha por paciente. Linha e coluna contam do zero, como no
-- XlsxWriter.
with resumo as (
    select * from {{ ref('documento_planilha_abas') }} where leito is null
),

coletas as (
    select
        pacientes.leito,
        count(distinct exames.coletado_em) as quantas,
        min(exames.coletado_em) as primeira,
        arg_min(exames.coleta_com_hora, exames.coletado_em) as primeira_com_hora,
        max(exames.coletado_em) as ultima,
        arg_max(exames.coleta_com_hora, exames.coletado_em) as ultima_com_hora
    from {{ ref('preparado_pacientes') }} as pacientes
    left join {{ ref('preparado_exames') }} as exames on exames.chave_paciente = pacientes.chave_paciente
    group by pacientes.leito
),

culturas as (
    select leito, count(*) as quantas from {{ ref('preparado_culturas') }} group by leito
),

pendentes as (
    select leito, count(*) as quantas from {{ ref('preparado_exames_pendentes') }} group by leito
),

-- uma linha por paciente, com o que vai em cada coluna do cabeçalho
pacientes as (
    select
        abas.ordem + 3 as linha,
        pacientes.leito as "Leito",
        upper(trim(pacientes.nome)) as "Paciente",
        coalesce(strftime(dias.internado_desde, '%d/%m/%Y'), '?') as "DIH",
        cast(coletas.quantas as varchar) as "Coletas",
        coalesce({{ dia_e_hora('coletas.primeira', 'coletas.primeira_com_hora', '%d/%m/%y') }}, '') as "Primeira",
        coalesce({{ dia_e_hora('coletas.ultima', 'coletas.ultima_com_hora', '%d/%m/%y') }}, '') as "Última",
        cast(coalesce(culturas.quantas, 0) as varchar) as "Culturas",
        cast(coalesce(pendentes.quantas, 0) as varchar) as "Pendentes"
    from {{ ref('documento_planilha_abas') }} as abas
    inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.leito = abas.leito
    inner join {{ ref('contas_dias') }} as dias on dias.leito = abas.leito
    inner join coletas on coletas.leito = abas.leito
    left join culturas on culturas.leito = abas.leito
    left join pendentes on pendentes.leito = abas.leito
),

celulas_dos_pacientes as (
    unpivot pacientes on columns(* exclude (linha)) into name titulo value texto
),

titulos_das_colunas as (
    select ordem - 1 as coluna, titulo from {{ ref('colunas_da_planilha') }} where aba = 'resumo'
),

celulas as (
    -- a faixa do título vai até a última coluna
    select 0 as linha, coluna, case when coluna = 0 then resumo.titulo end as texto, null as numero, 'titulo' as elemento
    from resumo cross join titulos_das_colunas
    union all
    select 1, 0, nota, null, 'nota' from resumo
    union all
    select 3, coluna, titulo, null, 'cabecalho_do_resumo' from titulos_das_colunas
    union all
    select
        celulas_dos_pacientes.linha,
        titulos_das_colunas.coluna,
        case when not e_contagem then nullif(celulas_dos_pacientes.texto, '') end,
        case when e_contagem then cast(celulas_dos_pacientes.texto as integer) end,
        case titulo when 'Leito' then 'leito_do_resumo' when 'Paciente' then 'paciente_do_resumo' else 'celula_do_resumo' end
    from celulas_dos_pacientes
    inner join titulos_das_colunas using (titulo)
    cross join lateral (select titulo in ('Coletas', 'Culturas', 'Pendentes') as e_contagem) as tipo
)

select
    resumo.aba,
    celulas.linha,
    celulas.coluna,
    celulas.coluna as ultima_coluna,
    celulas.texto,
    cast(celulas.numero as double) as numero,
    celulas.elemento,
    cast(null as varchar) as cor_do_fundo,
    cast(null as varchar) as formato_do_numero,
    cast(null as double) as altura
from celulas cross join resumo
