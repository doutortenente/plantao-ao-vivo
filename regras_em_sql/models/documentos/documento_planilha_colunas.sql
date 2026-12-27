-- A largura das colunas de cada aba; as das coletas são uma faixa só. Conta do zero. Em pixels porque é o que o Excel usa:
-- 7 por caractere no Calibri 11, sem a fração.
with ultimas as (
    select aba, max(ultima_coluna) as ultima
    from (
        select aba, ultima_coluna from {{ ref('documento_planilha_exames') }}
        union all
        select aba, ultima_coluna from {{ ref('documento_planilha_culturas') }}
    )
    group by aba
)

select
    abas.aba,
    larguras.ordem - 1 as primeira,
    -- a largura da coleta vale até a última coluna que a aba usa
    case when larguras.titulo = 'coleta' then greatest(ultimas.ultima, larguras.ordem - 1) else larguras.ordem - 1 end as ultima,
    cast(floor(larguras.largura * 7) as integer) as largura_em_pixels
from {{ ref('documento_planilha_abas') }} as abas
inner join {{ ref('colunas_da_planilha') }} as larguras
    on larguras.aba = case when abas.leito is null then 'resumo' else 'paciente' end
left join ultimas on ultimas.aba = abas.aba
