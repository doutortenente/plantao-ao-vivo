-- Leito × texto × frase × droga em bomba da folha: a frase da Impressão, do Plano ou da pendência que cita a droga e tem
-- número, ao lado da dose de contas_bombas. A frase acaba no ponto e vírgula, na quebra de linha ou no ponto antes de
-- maiúscula; o de "aprox. 0,5" não a acaba. O número é da droga citada mais perto antes dele; com uma droga só, é dela.
-- O número com a unidade da folha é comparado com a última dose: tem de ser ela, arredondada às casas do texto, sem mudar
-- mais que tolerancia_da_dose_citada. Na faixa ("0,45-0,71"), a última é uma das pontas, ou está dentro e a maior é o fim.
-- Se nenhum bate, diverge; se todos batem, a frase fica muda. Todo o resto é sem_comparacao, seja qual for a palavra em
-- volta, com o que é incerto: o número antes das duas drogas da frase e a faixa que só contém a última dose.
with nomes as (
    select droga, droga as nome from {{ ref('drogas_em_bomba') }}
    union
    select droga, marca from {{ ref('marcas_das_bombas') }}
    union
    select droga, apelido from {{ ref('apelidos_das_bombas') }}
),

-- dose: "0,83 mcg/kg/min", "0,45-0,71 mcg/kg.min", "0,83 mcg por kg por min"
padroes as (
    select
        '\b(?:' || (select string_agg(nome, '|' order by length(nome) desc, nome) from nomes) || ')' as nome,
        '(?:(\d+(?:,\d+)?)\s*(?:-|–|a|ate)\s*)?(\d+(?:,\d+)?)\s*('
        || string_agg(grafia, '|' order by length(grafia) desc, grafia) filter (where parte = 'quantidade')
        || ')(?:(?:\s*(?:[/·*.]|por\b))?\s*(kg)(?:\^?-1|⁻¹)?(?:\s*(?:[/·*.]|por\b))?|\s*(?:[/·*.]|por\b))\s*('
        || string_agg(grafia, '|' order by length(grafia) desc, grafia) filter (where parte = 'tempo') || ')\b' as dose
    from {{ ref('grafias_das_unidades') }}
),

textos as (
    select leito, case secao when 'impressao' then 'a Impressão' else 'o Plano' end as onde, texto
    from {{ ref('preparado_textos_da_evolucao') }}
    where secao in ('impressao', 'plano')
    union all
    select leito, 'a pendência da ficha', texto
    from {{ ref('preparado_quadros_da_ficha') }}
    where quadro = 'pendencia'
),

-- achados: os nomes de droga e os números da frase, na ordem do texto. "nora0,9" se separa, e a barra desfaz a faixa de
-- "D2 a 7 mg/h", que tem letra colada. chr(160) é o espaço que não quebra, do Word
frases as (
    select distinct
        leito,
        onde,
        trim(frase) as frase,
        regexp_extract_all(
            regexp_replace(
                regexp_replace({{ numeros_com_virgula(sem_acento('frase')) }}, '(' || padroes.nome || ')(\d)', '\1 \2', 'g'),
                '([a-z]\d+(?:,\d+)?)\s*(?:-|–|a|ate)\s*(\d)', '\1 | \2', 'g'),
            padroes.nome || '\b|' || padroes.dose || '|\d+(?:,\d+)?') as achados
    from (
        select *, unnest(regexp_split_to_array(
            regexp_replace(replace(texto, chr(160), ' '), '(?m)\.(\s*$|\s+\p{Lu})', ';\1', 'g'), '[;\n]')) as frase
        from textos
    )
    cross join padroes
),

-- dono nulo: numa frase de duas drogas, o número que vem antes delas
com_dono as (
    select
        frases.* exclude (achados),
        nomes.droga,
        coalesce(nullif(regexp_extract(achado, padroes.dose, 2), ''), achado) as escrito,
        {{ decimal_do_texto('escrito') }} as numero,
        coalesce({{ decimal_do_texto('regexp_extract(achado, padroes.dose, 1)') }}, numero) as inicio,  -- o da faixa
        0.5 / power(10, length(split_part(escrito, ',', 2))) as meia_casa,
        quantidades.unidade || if(regexp_extract(achado, padroes.dose, 4) = '', '/', '/kg/') || tempos.unidade as unidade,
        coalesce(
            last_value(nomes.droga ignore nulls) over (da_frase order by posicao),
            if(min(nomes.droga) over da_frase = max(nomes.droga) over da_frase, min(nomes.droga) over da_frase, null)) as dono
    from (select *, unnest(achados) as achado, generate_subscripts(achados, 1) as posicao from frases) as frases
    cross join padroes
    left join nomes on nomes.nome = achado
    left join {{ ref('grafias_das_unidades') }} as quantidades
        on quantidades.grafia = regexp_extract(achado, padroes.dose, 3)
    left join {{ ref('grafias_das_unidades') }} as tempos on tempos.grafia = regexp_extract(achado, padroes.dose, 5)
    window da_frase as (partition by leito, onde, frase)
),

-- cada droga da frase com cada número dela; bate é nulo no número que não se compara
comparados as (
    select
        citadas.*,
        bombas.nome,
        bombas.unidade_da_dose,
        bombas.ultima_dose as ultima,
        bombas.doses as na_folha,
        if(numeros.inicio < numeros.numero, regexp_extract(numeros.achado, '[\d,]+') || ' - ', '') || numeros.escrito as citado,
        least(numeros.meia_casa, tolerancia.valor * ultima) as folga,
        if(
            numeros.dono = citadas.droga and numeros.unidade = lower(bombas.unidade_da_dose),
            abs(ultima - numeros.numero) <= folga
            or numeros.inicio < numeros.numero and (
                abs(ultima - numeros.inicio) <= folga
                or ultima > numeros.inicio
                and abs(bombas.maior_dose - numeros.numero) <= least(numeros.meia_casa, tolerancia.valor * bombas.maior_dose)),
            null) as bate,
        numeros.dono is null
        or not bate and ultima between least(numeros.inicio, numeros.numero) - folga
            and greatest(numeros.inicio, numeros.numero) + folga as incerto
    from (select distinct leito, onde, frase, droga from com_dono where droga is not null) as citadas
    inner join com_dono as numeros using (leito, onde, frase)
    inner join {{ ref('contas_bombas') }} as bombas on bombas.leito = citadas.leito and bombas.droga = citadas.droga
    cross join {{ parametro('tolerancia_da_dose_citada') }} as tolerancia
    where numeros.droga is null
)

select
    leito,
    onde,
    frase,
    nome,
    unidade_da_dose as unidade,
    ultima,
    na_folha,
    string_agg(distinct citado, ' e ' order by citado) filter (where bate is not null) as citado,
    coalesce(not bool_or(bate) and not bool_or(incerto), false) as diverge,
    not diverge and (bool_or(incerto) or not coalesce(bool_and(bate), false)) as sem_comparacao
from comparados
group by all
