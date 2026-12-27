-- Leito × texto × dose: cada dose por tempo, e cada vazão de bomba, que a Impressão, o Plano e as pendências da ficha citam, ao
-- lado da que a folha dá. O texto é do leitor; a conta é de contas_bombas. A procura é pela dose, e não pelo nome da droga:
-- dose que não se compara (sem droga conhecida ao lado, em outra unidade, sem unidade, ou sem dose na folha) sai com o motivo.
-- diverge: o citado não é a última dose arredondada às casas que o texto usa, ou o arredondamento muda mais que
-- tolerancia_da_dose_citada ("0,6" por 0,58 passa; "0,1" por 0,07, não). Na faixa ("0,45-0,6"), a última tem de estar dentro
-- e a maior tem de ser o fim dela. Numa série ("0,6 => 0,4", "de 0,6 para 0,4") vale o último. Limite, meta, ordem de mudar a
-- dose e valor de outro dia não são citação.
with nomes as (
    select droga, droga as nome from {{ ref('drogas_em_bomba') }}
    union
    select droga, marca from {{ ref('marcas_das_bombas') }}
    union
    -- a sigla só vale em maiúsculas ("NA" não é "na"): sai marcada antes de o texto ir para minúsculas
    select droga, case when apelido = lower(apelido) then apelido else 'sigla_' || lower(apelido) end
    from {{ ref('apelidos_das_bombas') }}
),

grafias as (
    select
        (select string_agg(nome, '|' order by length(nome) desc, nome) from nomes) as nome,
        (select string_agg(apelido, '|') from {{ ref('apelidos_das_bombas') }} where apelido <> lower(apelido)) as sigla,
        string_agg(grafia, '|' order by length(grafia) desc, grafia) filter (where parte = 'quantidade') as quantidade,
        string_agg(grafia, '|' order by length(grafia) desc, grafia) filter (where parte = 'tempo') as tempo,
        '\d+(?:,\d+)?' as numero,
        -- "manteve-se" não é condição
        '(?:^|[^-\w])(?:se|caso|quando|iniciar|aumentar|subir|reduzir|baixar|titular|ajustar)\b' as ordem
    from {{ ref('grafias_das_unidades') }}
),

-- "mcg/kg/min", "mcg/kg.min", "mcg·kg-1·min-1", "mcg / kg / minuto", "mcg por kg por min", "ui/h"
unidades as (
    select
        *,
        '(?:' || quantidade || ')(?:(?:\s*(?:/|·|\*|por\b)\s*|\.|\s+)?kg(?:\^?-1|⁻¹)?(?:\s*(?:/|·|\*|por\b)\s*|\.|\s+)?'
        || '|\s*(?:/|·|\*|por\b)\s*|\.)(?:' || tempo || ')\b(?:\^?-1|⁻¹)?' as unidade
    from grafias
),

-- grupos: o caractere de antes ("19/12 - 0,3" não é faixa), o começo da faixa (dois jeitos), o número, a quantidade, kg e o tempo
padroes as (
    select
        *,
        '(^|[^\d/,])(?:' || numero || '(?:\s*' || unidade || ')?\s*(?:=>|para|p/)\s*)*'
        || '(?:entre\s*(' || numero || ')(?:\s*' || unidade || ')?\s*e\s*'
        || '|(' || numero || ')(?:\s*' || unidade || ')?\s*(?:-|–|ate|a)\s*)?'
        || '(' || numero || ')\s*'
        || replace(replace(replace(unidade, '(?:' || quantidade, '(' || quantidade), '(?:' || tempo, '(' || tempo), 'kg', '(kg)')
        as dose
    from unidades
),

textos as (
    select *, row_number() over (order by leito, onde, texto) as numero_do_texto
    from (
        select leito, case secao when 'impressao' then 'a Impressão' else 'o Plano' end as onde, texto
        from {{ ref('preparado_textos_da_evolucao') }}
        where secao in ('impressao', 'plano')
        union all
        select leito, 'a pendência da ficha', texto
        from {{ ref('preparado_quadros_da_ficha') }}
        where quadro = 'pendencia'
    )
),

preparados as (
    -- chr(160) é o espaço que não quebra, do Word
    select
        textos.* exclude (texto),
        {{ numeros_com_virgula(sem_acento(
            "regexp_replace(regexp_replace(replace(textos.texto, chr(160), ' '), '→|-+>', '=>', 'g'), "
            ~ "'\\b(' || padroes.sigla || ')\\b', 'sigla_\\1', 'g')")) }} as texto
    from textos
    cross join padroes
),

-- posição ímpar é texto, par é dose: "nora ", "#|0,3|mcg|kg|min", " e vaso ", …
partidos as (
    select
        preparados.* exclude (texto),
        string_split(
            regexp_replace(preparados.texto, padroes.dose, '\1¦\2\3|\4|\5|\6|\7¦', 'g'), '¦') as partes
    from preparados
    cross join padroes
),

doses as (
    select
        leito,
        onde,
        numero_do_texto,
        posicao,
        string_split(partes[posicao], '|') as dose,
        partes[posicao - 1] as antes,
        partes[posicao + 1] as depois
    from (select *, unnest(range(2, len(partes), 2)) as posicao from partidos)
),

-- vale o nome de "de <droga>" logo depois da dose ou o mais perto antes dela; na falta dos dois, o da dose de antes, se esta
-- só a continua ("0,3 mcg/kg/min (12 ml/h)"), ou qualquer um logo depois
com_nomes as (
    select
        doses.*,
        string_split(regexp_replace(doses.antes, '\b(' || padroes.nome || ')\b', '¦\1~', 'g'), '¦')[-1] as ultimo_nome,
        nullif(regexp_extract(doses.depois, '^\s*d[aeo]\s+(' || padroes.nome || ')\b', 1), '') as nome_depois_de,
        nullif(regexp_extract(doses.depois, '^[\s(:–-]*(?:(?:em|com)\s+)?(' || padroes.nome || ')\b', 1), '') as nome_solto,
        padroes.ordem
    from doses
    cross join padroes
),

com_droga as (
    select
        *,
        case
            when nome_depois_de is not null then nome_depois_de
            when regexp_matches(depois, '^\s*d[aeo]\s+(diurese|dieta|soro|sf|sg|rl|agua)\b') then null
            when contains(ultimo_nome, '~') and regexp_full_match(split_part(ultimo_nome, '~', 2), '[^;]{0,30}')
                then split_part(ultimo_nome, '~', 1)
        end as nome,
        -- o que fala desta dose: do nome até ela ou, sem nome antes, o que vem logo antes dela
        case
            when nome is not distinct from split_part(ultimo_nome, '~', 1) then split_part(ultimo_nome, '~', 2)
            else right(antes, 30)
        end as perto,
        case
            when nome is not distinct from split_part(ultimo_nome, '~', 1)
                then left(antes, length(antes) - length(ultimo_nome) + 1)
            else ''
        end as antes_do_nome,
        nome is null and regexp_full_match(antes, '[\s(,=:/-]*(?:=>|ou)?[\s(]*') as continua
    from com_nomes
),

lidas as (
    select
        *,
        regexp_matches(
            perto,
            '((^|[^=])[<>≥≤]|\b(acima|abaixo|alem) de|\b(maior|menor|superior|inferior) (que|a)|\b(para|ate)'
            || '|\b(meta|alvo|max\w*|minim\w*|teto)( [a-z]+){0,2}[.:]?)\s*$')
        or regexp_matches(antes_do_nome, '\b(meta|alvo)( \w+)? $')
        or (
            not regexp_matches(perto, '\b(hoje|agora|atual\w*)\b')
            and (
                regexp_matches(perto, '\b(ontem|anterior\w*|previ\w*|chegou)\b')
                or regexp_matches(perto, ordem)
                or regexp_matches(antes_do_nome, ordem || '( \w+)? $')
            )
        ) as nao_e_citacao
    from com_droga
),

herdadas as (
    select
        * replace (coalesce(nome, case when continua then lag(nome) over do_texto end, nome_solto) as nome),
        case when continua then coalesce(lag(nao_e_citacao) over do_texto, nao_e_citacao) else nao_e_citacao end as fora
    from lidas
    window do_texto as (partition by numero_do_texto order by posicao)
),

com_unidade as (
    select
        herdadas.leito,
        herdadas.onde,
        herdadas.nome as nome_da_droga,
        nullif(herdadas.dose[1], '') as inicio,
        herdadas.dose[2] as numero,
        quantidades.unidade || case when herdadas.dose[4] = 'kg' then '/kg' else '' end || '/' || tempos.unidade as unidade,
        ltrim(right(herdadas.antes, 30)) as antes,
        herdadas.perto
    from herdadas
    inner join {{ ref('grafias_das_unidades') }} as quantidades on quantidades.grafia = herdadas.dose[3]
    inner join {{ ref('grafias_das_unidades') }} as tempos on tempos.grafia = herdadas.dose[5]
    where not herdadas.fora
),

-- "nora 0,3", "nora 0,3 gama" e "nora 0,3 mkg/kg/min": sem unidade, ou com uma que não está na seed. "4 mg/ml" é a
-- concentração. A sigla fica de fora, porque "NA 142" é o sódio
sem_unidade as (
    select
        leito,
        onde,
        regexp_extract(achado, '\b(' || nome || ')\b', 1) as nome_da_droga,
        regexp_extract(achado, '(' || numero || ')[^\d]*$', 1) as numero,
        nullif(regexp_extract(achado, '[a-zµμ]+(?:\s*/\s*[a-z]+)+$'), '') as unidade
    from (
        select
            partidos.leito,
            partidos.onde,
            padroes.*,
            unnest(regexp_extract_all(
                parte,
                '(?:' || padroes.ordem || '\s+(?:\w+\s+)?)?\b(?:' || padroes.nome || ')\b[\s:(=]*'
                || '(?:(?:(?:na|em|a|com)\s+)?dose\s+(?:de\s+)?|(?:a|em|de|com)\s+)?' || padroes.numero
                || '\s*(?:=>|gamm?as?\b|(?:e|com|ou|para)\b|[-–;()+]|[,.](?:\D|$)|[a-zµμ]+(?:\s*/\s*[a-z]+)+|$)')) as achado
        from (select *, unnest(partes[1:len(partes):2]) as parte from partidos) as partidos
        cross join padroes
    )
    where
        not regexp_matches(achado, '\bsigla_')
        and not regexp_matches(achado, '^' || ordem)
        and not regexp_matches(achado, '/\s*(ml|l|dl|amp\w*|fr\w*)$')
),

-- volume por hora sem o nome da droga é soro, dieta ou diurese, e dose por dia é remédio de horário
citadas as (
    select leito, onde, nome_da_droga, inicio, numero, unidade, antes
    from com_unidade
    where
        case
            when unidade = 'ml/h'
                then nome_da_droga is not null
                    and not regexp_matches(perto, '\b(diurese|debito|dieta|tne|npt|soro|sf|sg|rl|agua|uf|dreno)\b')
            when starts_with(unidade, 'ml/') then false
            when ends_with(unidade, '/dia')
                then nome_da_droga is not null and regexp_full_match(perto, '[\s:(=]*((a|em|de|com|dose de) )?')
            else true
        end
    union all
    select leito, onde, nome_da_droga, null, numero, unidade, null
    from sem_unidade
),

comparadas as (
    select
        citadas.leito,
        citadas.onde,
        drogas.nome,
        coalesce(citadas.inicio || ' - ', '') || citadas.numero as citado,
        case
            when citadas.unidade = lower(drogas.unidade_da_dose) then drogas.unidade_da_dose
            else replace(citadas.unidade, 'ui', 'UI')
        end as unidade,
        citadas.antes,
        {{ decimal_do_texto('citadas.inicio') }} as inicio,
        {{ decimal_do_texto('citadas.numero') }} as numero,
        0.5 / power(10, length(split_part(citadas.numero, ',', 2))) as folga,
        {{ parametro('tolerancia_da_dose_citada') }} as tolerancia,
        case when citadas.unidade = 'ml/h' then bombas.ultima_vazao else bombas.ultima_dose end as ultima,
        case when citadas.unidade = 'ml/h' then bombas.maior_vazao else bombas.maior_dose end as maior,
        case when citadas.unidade = 'ml/h' then bombas.vazoes else bombas.doses end as na_folha,
        case
            when citadas.unidade is null then 'falta a unidade'
            when drogas.droga is null then 'nenhuma droga em bomba conhecida ao lado da dose'
            when bombas.droga is null then drogas.nome || ' não está nas bombas deste leito'
            when citadas.unidade not in ('ml/h', lower(drogas.unidade_da_dose))
                then 'a conta da folha é em ' || drogas.unidade_da_dose
            when ultima is null
                then 'a folha não dá a ' || case when citadas.unidade = 'ml/h' then 'vazão' else 'dose' end || ' de ' || drogas.nome
        end as sem_comparacao
    from citadas
    left join nomes on nomes.nome = citadas.nome_da_droga
    left join {{ ref('drogas_em_bomba') }} as drogas on drogas.droga = nomes.droga
    left join {{ ref('contas_bombas') }} as bombas on bombas.leito = citadas.leito and bombas.droga = nomes.droga
)

select distinct
    leito,
    onde,
    nome,
    -- sem a droga, o que está escrito antes da dose é o que a acha no texto
    coalesce(nome || ' ', replace(antes, 'sigla_', '')) || citado || coalesce(' ' || unidade, '') as trecho,
    citado,
    unidade,
    case when sem_comparacao is null then ultima end as ultima,
    case when sem_comparacao is null then na_folha end as na_folha,
    sem_comparacao,
    sem_comparacao is null and case
        when inicio is null then abs(ultima - numero) > folga or abs(ultima - numero) > tolerancia * ultima
        else ultima not between inicio - least(folga, tolerancia * ultima) and numero + least(folga, tolerancia * ultima)
            or abs(maior - numero) > least(folga, tolerancia * maior)
    end as diverge
from comparadas
