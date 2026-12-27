-- Valor que as duas leituras da folha de controle ou do laudo escaneado não escreveram igual. O papel decide, e quem errou se
-- corrige: sem isso o plantão não sai. O que não teve segunda leitura não reprova: vira o aviso folha_sem_segunda_leitura ou
-- laudo_sem_segunda_leitura.
with lidos as (
    select
        leitura,
        leito,
        arquivo,
        coluna,
        hora || {{ minuto_escrito('minuto') }} || ' h ' as quando,
        {{ posicao_da_hora('hora') }} * 60 + minuto as lugar,
        valor
    from {{ ref('preparado_leituras_da_folha') }}
    where leito in (select leito from {{ ref('preparado_leituras_da_folha') }} where leitura = 'segunda')
    union all
    select leitura, leito, arquivo, coluna, coleta || ': ', null, valor
    from {{ ref('preparado_leituras_dos_laudos') }}
),

divergentes as (
    select
        leito,
        arquivo,
        coluna,
        quando,
        lugar,
        string_agg(valor, ' e ' order by valor) filter (where leitura = 'primeira') as primeira,
        string_agg(valor, ' e ' order by valor) filter (where leitura = 'segunda') as segunda
    from lidos
    group by leito, arquivo, coluna, quando, lugar
    having primeira is distinct from segunda
)

select
    leito,
    arquivo,
    coluna,
    'L' || leito || ': as duas leituras divergem em ' || arquivo || '.json, ' || coluna || ' (primeira × segunda): '
    || string_agg(
        coalesce(quando, '') || coalesce(primeira, 'em branco') || ' × ' || coalesce(segunda, 'em branco'),
        ', ' order by lugar, quando) as mensagem
from divergentes
group by leito, arquivo, coluna
