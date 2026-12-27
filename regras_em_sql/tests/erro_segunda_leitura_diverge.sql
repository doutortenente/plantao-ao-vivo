-- Valor que as duas leituras da folha de controle não escreveram igual. O papel decide, e quem errou se corrige: sem isso
-- o plantão não sai. Leito sem segunda leitura não reprova: vira o aviso folha_sem_segunda_leitura.
with divergentes as (
    select
        leito,
        arquivo,
        coluna,
        hora,
        string_agg(valor, ' e ' order by valor) filter (where leitura = 'primeira') as primeira,
        string_agg(valor, ' e ' order by valor) filter (where leitura = 'segunda') as segunda
    from {{ ref('preparado_leituras_da_folha') }}
    where leito in (select leito from {{ ref('preparado_leituras_da_folha') }} where leitura = 'segunda')
    group by leito, arquivo, coluna, hora
    having primeira is distinct from segunda
)

select
    leito,
    arquivo,
    coluna,
    'L' || leito || ': as duas leituras divergem em ' || arquivo || '.json, ' || coluna || ' (primeira × segunda): '
    || string_agg(
        coalesce(hora || ' h ', '') || coalesce(primeira, 'em branco') || ' × ' || coalesce(segunda, 'em branco'),
        ', ' order by {{ posicao_da_hora('hora') }}) as mensagem
from divergentes
group by leito, arquivo, coluna
