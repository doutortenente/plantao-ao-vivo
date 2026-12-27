-- Leito × texto × droga: a dose ou a vazão de bomba que a Impressão, o Plano e as pendências da ficha citam com número e
-- unidade, ao lado da que a folha dá. O texto é do leitor; a conta é de contas_bombas. Só se compara o que tem par: droga com
-- dose calculada (ou vazão) e a mesma unidade. diverge: o citado não é a última dose arredondada às casas que o texto usa, ou
-- o arredondamento muda mais que tolerancia_da_dose_citada ("0,6" por 0,58 passa; "0,1" por 0,07, não). Na faixa
-- ("0,45-0,6"), a última tem de estar dentro e a maior tem de ser o fim dela. Numa série ("0,6 => 0,4") vale o último.
-- Limite, meta, ordem de mudar a dose e valor de outro dia não são citação.
with nomes as (
    select droga, droga as nome from {{ ref('drogas_em_bomba') }}
    union
    select droga, marca from {{ ref('marcas_das_bombas') }}
    union
    select droga, apelido from {{ ref('apelidos_das_bombas') }}
),

todos_os_nomes as (
    select string_agg(nome, '|' order by length(nome) desc, nome) as padrao
    from nomes
),

textos as (
    select
        leito, case secao when 'impressao' then 'a Impressão' else 'o Plano' end as onde, {{ sem_acento('texto') }} as texto
    from {{ ref('preparado_textos_da_evolucao') }}
    where secao in ('impressao', 'plano')
    union all
    select leito, 'a pendência da ficha', {{ sem_acento('texto') }}
    from {{ ref('preparado_quadros_da_ficha') }}
    where quadro = 'pendencia'
),

trechos as (
    -- "1.600" vira "1600" e "µg", "mcg"; a ordem e a condição saem com o nome, e cada trecho começa no nome da droga
    select
        textos.leito,
        textos.onde,
        unnest(string_split(
            regexp_replace(
                regexp_replace(
                    regexp_replace(regexp_replace(textos.texto, '(\d)\.(\d{3})\b', '\1\2', 'g'), '[µμu]g/', 'mcg/', 'g'),
                    '\b(se|caso|quando|meta|alvo|iniciar|aumentar|subir|reduzir|baixar|titular|ajustar)( \w+)? ('
                    || todos_os_nomes.padrao || ')\b', '', 'g'),
                '\b(' || todos_os_nomes.padrao || ')\b', '|\1~', 'g'),
            '|')) as trecho
    from textos
    cross join todos_os_nomes
),

lidos as (
    select
        leito,
        onde,
        split_part(trecho, '~', 1) as nome,
        regexp_extract(
            split_part(trecho, '~', 2),
            '^([^0-9<>≥≤;]{0,30}?)(?:\d+(?:,\d+)?\s*(?:[a-z]+(?:/[a-z]+)+)?\s*=>\s*)*(?:(\d+(?:,\d+)?)\s*(?:-|–|a)\s*)?'
            || '(\d+(?:,\d+)?)\s*([a-z]+(?:/[a-z]+)+)',
            ['entre', 'inicio', 'numero', 'unidade']) as achado
    from trechos
    where contains(trecho, '~')
),

citadas as (
    select
        lidos.leito,
        lidos.onde,
        nomes.droga,
        nullif(lidos.achado.inicio, '') as inicio,
        lidos.achado.numero as numero,
        regexp_replace(lidos.achado.unidade, '/hr?$', '/h') as unidade
    from lidos
    inner join nomes on nomes.nome = lidos.nome
    where
        lidos.achado.numero <> ''
        and not regexp_matches(
            lidos.achado.entre, '\b(para|ate|se|max\w*|min\w*|teto|meta|alvo|ontem|anterior|previ\w*|chegou)\b')
),

comparadas as (
    select
        citadas.leito,
        citadas.onde,
        bombas.nome,
        coalesce(citadas.inicio || ' - ', '') || citadas.numero as citado,
        case when citadas.unidade = 'ml/h' then citadas.unidade else bombas.unidade_da_dose end as unidade,
        {{ decimal_do_texto('citadas.inicio') }} as inicio,
        {{ decimal_do_texto('citadas.numero') }} as numero,
        0.5 / power(10, length(split_part(citadas.numero, ',', 2))) as folga,
        {{ parametro('tolerancia_da_dose_citada') }} as tolerancia,
        case when citadas.unidade = 'ml/h' then bombas.ultima_vazao else bombas.ultima_dose end as ultima,
        case when citadas.unidade = 'ml/h' then bombas.maior_vazao else bombas.maior_dose end as maior,
        case when citadas.unidade = 'ml/h' then bombas.vazoes else bombas.doses end as na_folha
    from citadas
    inner join {{ ref('contas_bombas') }} as bombas on bombas.leito = citadas.leito and bombas.droga = citadas.droga
    where citadas.unidade in ('ml/h', lower(bombas.unidade_da_dose))
)

select distinct
    leito,
    onde,
    nome,
    citado,
    unidade,
    ultima,
    na_folha,
    case
        when inicio is null then abs(ultima - numero) > folga or abs(ultima - numero) > tolerancia * ultima
        else ultima not between inicio - least(folga, tolerancia * ultima) and numero + least(folga, tolerancia * ultima)
            or abs(maior - numero) > least(folga, tolerancia * maior)
    end as diverge
from comparadas
where ultima is not null
