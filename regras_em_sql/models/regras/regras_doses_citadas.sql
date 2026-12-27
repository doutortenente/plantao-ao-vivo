-- Leito × texto × dose: cada dose por tempo, cada vazão de bomba e cada número solto perto do nome de uma droga em bomba, que a
-- Impressão, o Plano e as pendências da ficha citam, ao lado da que a folha dá. O texto é do leitor; a conta é de contas_bombas.
-- Todo número é classificado. O que é outra coisa (data, tempo, contagem, diluição, medida, volume ou dose de outro remédio,
-- limite, meta, ordem de mudar a dose, valor de outro dia) fica fora; o que se liga à droga e tem a unidade da folha é
-- comparado; todo o resto sai com o motivo em sem_comparacao. As palavras de cada classe são da seed palavras_da_dose_citada.
-- diverge: o citado não é a última dose arredondada às casas que o texto usa, ou o arredondamento muda mais que
-- tolerancia_da_dose_citada ("0,6" por 0,58 passa; "0,1" por 0,07, não). Na faixa ("0,45-0,6"), a última tem de estar dentro
-- e a maior tem de ser o fim dela. Numa série ("0,6 => 0,4", "de 0,6 para 0,4") vale o último.
{% set separador = "[,;.+¤§(]|\\be\\b" -%}
with nomes as (
    select droga, droga as nome from {{ ref('drogas_em_bomba') }}
    union
    select droga, marca from {{ ref('marcas_das_bombas') }}
    union
    -- a sigla só vale em maiúsculas ("NA" não é "na"): sai marcada antes de o texto ir para minúsculas
    select droga, case when apelido = lower(apelido) then apelido else 'sigla_' || lower(apelido) end
    from {{ ref('apelidos_das_bombas') }}
),

palavras as (
    select papel, padrao from {{ ref('palavras_da_dose_citada') }}
    union
    select 'medida', {{ sem_acento('nome') }}
    from (
        select unnest([codigo, rotulo]) as nome from {{ ref('sinais_vitais') }}
        union
        select unnest([nome_na_planilha, rotulo_na_evolucao, rotulo_na_ficha]) from {{ ref('analitos') }}
    )
    where regexp_full_match({{ sem_acento('nome') }}, '[a-z0-9 -]+')
    union
    select 'farmaco', farmaco from {{ ref('farmacos') }} where farmaco not in (select nome from nomes)
    union
    select 'volume', radical || case when palavra_inteira then '' else '\w*' end
    from {{ ref('itens_do_balanco') }}
    where lado = 'perda'
),

grafias as (
    select
        (select string_agg(nome, '|' order by length(nome) desc, nome) from nomes) as droga,
        (select string_agg(apelido, '|') from {{ ref('apelidos_das_bombas') }} where apelido <> lower(apelido)) as sigla,
        (select list(distinct lower(unidade_da_dose)) from {{ ref('drogas_em_bomba') }} where grupo = 'DVA') as unidades_da_sigla,
        {% for papel in ['ligacao', 'ordem', 'outro_dia', 'hoje', 'sem_certeza', 'limite', 'volume', 'diluente', 'farmaco',
            'medida', 'unidade_de_outra_coisa', 'contagem', 'contagem_de_um', 'via', 'resgate'] -%}
        (
            select string_agg(padrao, '|' order by length(padrao) desc, padrao) from palavras where papel = '{{ papel }}'
        ) as {{ papel }},
        {% endfor -%}
        (select string_agg(padrao, '|') from palavras where papel = 'medida' and length(padrao) > 2) as medida_longa,
        string_agg(grafia, '|' order by length(grafia) desc, grafia) filter (where parte = 'quantidade') as quantidade,
        string_agg(grafia, '|' order by length(grafia) desc, grafia) filter (where parte = 'tempo') as tempo,
        '\d+(?:,\d+)?' as numero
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

padroes as (
    select
        * exclude (unidade),
        -- grupos: o caractere de antes ("19/12 - 0,3" não é faixa), o começo da faixa (dois jeitos), o número e a unidade
        '(^|[^\d/,])(?:' || numero || '(?:\s*' || unidade || ')?\s*(?:=>|para)\s*)*'
        || '(?:entre\s*(' || numero || ')(?:\s*' || unidade || ')?\s*e\s*'
        || '|(' || numero || ')(?:\s*' || unidade || ')?\s*(?:-|–|ate|a)\s*)?'
        || '(' || numero || ')\s*(' || unidade || ')' as dose,
        -- o que não é dose de bomba, pelo que vem no próprio número: diluição e concentração, ampolas, data, hora, cruzes, ordinal,
        -- "2 x 100 ml", dose avulsa ("2 mg EV"), tempo, contagem e medida com unidade
        numero || '\s*(?:[a-zµμ]+\s*)?/\s*(?:' || numero || '\s*)?(?:ml|l|dl|mm3|amp\w*|fr\w*)\b'
        || '|' || numero || '\s*(?:m?g|mcg|ui|u)\s*(?:em|\+)\s*' || numero || '\s*ml(?:\s*[,;.)]|\s+(?:de|a|em|sf|sg)\b|\s*$)'
        || '|' || numero || '\s*amp\w*(?:\s*(?:/|\+|em)\s*' || numero || '(?:\s*ml)?)?\b'
        || '|\d+(?:/\d+)+\b(?:\s*h\b)?|\d{1,2}\s*[:h]\s*\d{2}\b(?:\s*h\b)?|\d+\+(?:/\d\+)?|' || numero || '\s*[º°ª]'
        || '|' || numero || '\s*x\s*' || numero || '(?:\s*ml)?\b|\d+x\b|\d+\s*x\s*(?:/|ao\b|por\b|de\b)'
        || '|' || numero || '\s*m?g\s+(?:(?:' || via || ')\b|\d+\s*(?:/|x))'
        -- "3 acessos" e "1 acesso" são contagem; "9,9 via acesso central", não
        || '|' || numero || '\s*(?:' || unidade_de_outra_coisa || ')\b|\d+\s*(?:' || contagem || ')\b|0?1\s*(?:' || contagem_de_um || ')\b'
            as outra_coisa,
        -- número solto, com a unidade incompleta ou fora da seed: "9,9", "9,9 mcg", "9,9 mkg/kg/min"
        '(' || numero || ')(?:\s*([a-zµμ]+(?:\s*/\s*[a-zµμ]+)+|(?:' || quantidade || ')(?:\s*/\s*kg)?)\b)?' as solto,
        '^(' || quantidade || ').*?(' || tempo || ')(?:\^?-1|⁻¹)?$' as partes_da_unidade,
        '[^\w]*(?:\b(?:' || ligacao || ')\b[^\w]*)*' as so_ligacao,
        -- o número é do nome mais perto antes dele, se nada os separa; o nome curto ("na", "k") só vale colado ao número
        '\b(?:' || volume || '|' || farmaco || '|' || diluente || ')\b[^,;.)¤§]*$' as de_outro,
        '\b(?:' || medida || ')\b[^\w¤§]*(?:(?:de|em|a|era|foi|entre|' || limite || '|' || hoje || '|' || outro_dia
        || ')\b[^\w¤§]*)*$|(?:[,;.(¤§]|\be)\s*(?:\w+\s+){0,2}(?:' || medida_longa || ')\b[^,;.)¤§]*$' as de_medida,
        '((^|[^=])[<>≥≤]|\b(acima|abaixo|alem) de|\b(maior|menor|superior|inferior) (que|a)|\bate'
        || '|\b(' || limite || ')( [a-z]+){0,2}[.:]?)\s*$' as no_limite,
        -- "manteve-se" não é condição
        '(?:^|[^-\w])(?:se|caso|quando)' as condicao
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
    -- chr(160) é o espaço que não quebra, do Word. A sigla só vale colada ao número ou depois da dose: "NA DOSE DE" é
    -- preposição. A porcentagem sai: nunca é dose, e "SF 0,9%" é o nome do soro
    select
        textos.* exclude (texto),
        regexp_replace(regexp_replace(regexp_replace(regexp_replace(
            {{ numeros_com_virgula(sem_acento(
                "regexp_replace(regexp_replace(regexp_replace(replace(textos.texto, chr(160), ' '), '→|-+>', '=>', 'g'), "
                ~ "'\\b(' || padroes.sigla || ')(\\s*[:(=]?\\s*(?:(?i:a|em|de|com)\\s+)?\\d)', 'sigla_\\1\\2', 'g'), "
                ~ "'((?i:min\\w*)\\s*(?:(?i:de)\\s+|\\())(' || padroes.sigla || ')\\b', '\\1sigla_\\2', 'g')")) }},
            '\bp/', 'para ', 'g'),
            '\bc/', 'com ', 'g'),
            '\b(' || padroes.droga || ')(\d)', '\1 \2', 'g'),
            '\s*' || padroes.numero || '\s*%', '', 'g') as texto
    from textos
    cross join padroes
),

-- posição ímpar é texto, par é número: "nora ", "#|0,3|mcg/kg/min||", " e vaso ", …; o que é outra coisa vira "¤" no texto
partidos as (
    select
        preparados.* exclude (texto),
        string_split(
            replace(
                regexp_replace(
                    preparados.texto,
                    padroes.dose || '|(^|[^\w,/])(?:' || padroes.outra_coisa || '|' || padroes.solto || ')',
                    '\1\6¦\2\3|\4|\5|\7|\8¦', 'g'),
                '¦||||¦', '¤'),
            '¦') as partes
    from preparados
    cross join padroes
),

numeros as (
    select
        leito,
        onde,
        numero_do_texto,
        posicao,
        string_split(partes[2 * posicao], '|') as achado,
        partes[2 * posicao - 1] as desde_o_ultimo,
        partes[2 * posicao + 1] as depois,
        array_to_string(partes[1:2 * posicao - 1:2], '§') as antes
    from (select *, unnest(range(1, len(partes) // 2 + 1)) as posicao from partidos)
),

-- por_tempo: a dose tem unidade inteira. No número solto, a unidade é a que está escrita, ou nula
com_unidade as (
    select
        numeros.* exclude (achado),
        nullif(numeros.achado[1], '') as inicio,
        numeros.achado[2] || numeros.achado[4] as numero,
        numeros.achado[2] <> '' as por_tempo,
        case
            when numeros.achado[2] = '' then nullif(numeros.achado[5], '')
            else quantidades.unidade || case when contains(numeros.achado[3], 'kg') then '/kg' else '' end || '/' || tempos.unidade
        end as unidade
    from numeros
    cross join padroes
    left join {{ ref('grafias_das_unidades') }} as quantidades
        on quantidades.grafia = regexp_extract(numeros.achado[3], padroes.partes_da_unidade, 1)
    left join {{ ref('grafias_das_unidades') }} as tempos
        on tempos.grafia = regexp_extract(numeros.achado[3], padroes.partes_da_unidade, 2)
),

-- cada nome de droga antes do número abre um pedaço: "¦nora~ em desmame, ". A menção é o número de nomes até ali
com_nomes as (
    select
        com_unidade.*,
        string_split(regexp_replace(antes, '\b(' || padroes.droga || ')\b', '¦\1~', 'g'), '¦') as pedacos,
        len(pedacos) as mencao,
        nullif(regexp_extract(depois, '^\s*d[aeo]\s+(' || padroes.droga || ')\b', 1), '') as nome_depois_de,
        nullif(regexp_extract(
            depois, case when por_tempo then '^[\s(:–-]*(?:(?:em|com)\s+)?(' else '^\s*\((' end || padroes.droga || ')\b', 1), '')
        as nome_solto,
        -- só continua o número de antes: "0,3 mcg/kg/min (12 ml/h)", "1,8 (17/12) => 3,7"
        regexp_full_match(regexp_replace(desde_o_ultimo, '\([¤\s]*\)', '', 'g'), '[\s(=:/–-]*(?:=>|ou|a|e|ate)?[\s(+–-]*') as continua
    from com_unidade
    cross join padroes
),

-- vale o nome de "de <droga>" logo depois do número, ou o mais perto antes dele, até 60 letras; na falta dos dois, o que vem
-- logo depois. perto: o que há entre o nome e o número; ultimo_trecho: o que há depois da última vírgula de perto
com_droga as (
    select
        com_nomes.*,
        nome_depois_de is null and mencao > 1 and regexp_full_match(split_part(pedacos[-1], '~', 2), '\s*;?[^;]{0,60}') as nome_antes,
        case
            when nome_depois_de is not null then nome_depois_de
            when nome_antes then split_part(pedacos[-1], '~', 1)
            else nome_solto
        end as nome,
        -- o soro em que a droga está diluída sai ("em SF", "4 ampolas + SF"); em "com SF" não dá para saber de quem é o número
        regexp_replace(
            regexp_replace(
                case when nome_antes then split_part(pedacos[-1], '~', 2) else right(desde_o_ultimo, 60) end,
                '(\b(?:em|no|na)\s+|¤\s*(?:\+|em|de)?\s*)(?:' || padroes.diluente || ')\b', '\1¤', 'g'),
            '\bcom (?:' || padroes.diluente || ')\b', 'com_diluente', 'g') as perto,
        case when nome_antes then array_to_string(pedacos[:-2], '') else '' end as antes_do_nome,
        string_split_regex(perto, '{{ separador }}')[-1] as ultimo_trecho,
        regexp_full_match(perto, padroes.so_ligacao) as ligado,
        ligado or regexp_full_match(ultimo_trecho, padroes.so_ligacao) as ligado_no_fim,
        -- a sigla é ambígua: "NA 142" é o sódio e "NE 60 ml/h", a dieta enteral
        coalesce(starts_with(nome, 'sigla_'), false) and not coalesce(list_contains(padroes.unidades_da_sigla, unidade), false)
        or regexp_matches(depois, '^\s*d[aeo]s?\s+(?:' || padroes.volume || '|' || padroes.farmaco || '|' || padroes.diluente || ')\b')
        or (nome_depois_de is null and regexp_matches(perto, padroes.de_outro)) as de_outro,
        not por_tempo and regexp_matches(perto, padroes.de_medida) as de_medida,
        regexp_matches(perto, padroes.no_limite)
        or regexp_matches(antes_do_nome, '\b(' || padroes.limite || ')( \w+)? $')
        or regexp_matches(antes_do_nome || perto, '\b(' || padroes.resgate || ')\b[^,;.)¤§]*$')
        or (
            not regexp_matches(ultimo_trecho, '\b(' || padroes.hoje || ')\b')
            and (
                regexp_matches(ultimo_trecho, '\b(' || padroes.outro_dia || '|' || padroes.ordem || ')\b')
                or regexp_matches(ultimo_trecho, padroes.condicao || '(\s+\w+[aei]r\b.*|\s*)$')
                or regexp_matches(antes_do_nome, '(\b(' || padroes.ordem || ')|' || padroes.condicao || ')( \w+)? $')
            )
        ) as nao_e_a_de_agora,
        -- "subiu para 0,3" é a dose de agora; "desmame para 0,3" pode ser a que se quer
        regexp_matches(ultimo_trecho, '\bpara\s*$')
        and not regexp_matches(ultimo_trecho, '(iu|eu|ou|foi|ndo|[aei]d[oa]s?)(\s+\w+)?\s+para\s*$')
        or regexp_matches(ultimo_trecho, '\b(' || padroes.sem_certeza || ')\b')
        or regexp_matches(ultimo_trecho, padroes.condicao || '\s')
        and not regexp_matches(ultimo_trecho, '\bse (' || padroes.ligacao || ')\b') as sem_certeza
    from com_nomes
    cross join padroes
),

-- o número que só continua outro é do mesmo dono, e está fora pelo mesmo motivo
com_dono as (
    select
        * replace (
            coalesce(de_medida or first_value(de_medida) over da_serie, false) as de_medida,
            coalesce(nao_e_a_de_agora or first_value(nao_e_a_de_agora) over da_serie, false) as nao_e_a_de_agora,
            coalesce(de_outro or (not por_tempo and first_value(de_outro) over da_serie), false) as de_outro)
    from (select *, count_if(not continua) over (partition by numero_do_texto order by posicao) as serie from com_droga)
    window da_serie as (partition by numero_do_texto, serie order by posicao)
),

-- a droga da dose por tempo: nenhuma, se outro nome está no meio ("nora em desmame, xis 5 mcg/kg/min")
doses as (
    select
        * replace (
            case
                when de_outro then null
                when nome_antes and unidade <> 'ml/h' and not ligado_no_fim and regexp_matches(perto, '{{ separador }}') then null
                else nome
            end as nome),
        unidade = 'ml/h' and nome_antes and not ligado as vazao_sem_dono
    from com_dono
    where por_tempo and not nao_e_a_de_agora
),

-- volume por hora sem o nome da droga é soro, dieta ou diurese, e dose por dia é remédio de horário
citadas_por_tempo as (
    select *
    from doses
    where
        case
            when unidade = 'ml/h' or ends_with(unidade, '/dia') then nome is not null
            else not starts_with(unidade, 'ml/')
        end
),

-- o primeiro número solto de cada menção da droga que não tem dose por tempo: "nora 0,3", "nora mantida, 0,3 mcg". O volume do
-- diluente não conta, e na frase seguinte só conta o número ligado à droga ("Mantenho nora. Atual 0,3")
soltos as (
    select *
    from com_dono
    where
        not por_tempo
        and nome is not null
        and not (de_outro or de_medida or nao_e_a_de_agora)
        and not (coalesce(unidade in ('ml', 'cc'), false) and regexp_matches(perto, '\bdilu|[¤§]'))
        and (not contains(perto, '. ') or ligado_no_fim)
        and not exists (
            select 1
            from citadas_por_tempo as da_mencao
            where da_mencao.numero_do_texto = com_dono.numero_do_texto
                and da_mencao.mencao = com_dono.mencao
                and da_mencao.nome is not distinct from com_dono.nome
        )
    qualify row_number() over (partition by numero_do_texto, mencao, nome order by posicao) = 1
),

citadas as (
    select leito, onde, nome, inicio, numero, unidade, desde_o_ultimo, sem_certeza, vazao_sem_dono
    from citadas_por_tempo
    union all
    select leito, onde, nome, null, numero, unidade, null, false, false
    from soltos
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
        ltrim(right(citadas.desde_o_ultimo, 30)) as antes,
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
            when citadas.vazao_sem_dono then 'não dá para saber se a vazão é de ' || drogas.nome
            when citadas.sem_certeza then 'não dá para saber se é a dose de agora'
            when ultima is null
                then 'a folha não dá a ' || case when citadas.unidade = 'ml/h' then 'vazão' else 'dose' end || ' de ' || drogas.nome
        end as sem_comparacao
    from citadas
    left join nomes on nomes.nome = citadas.nome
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
