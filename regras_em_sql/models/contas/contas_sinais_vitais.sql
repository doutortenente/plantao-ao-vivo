-- Leito × codigo: máximo e mínimo do que se lê na janela pedida, e uma flag "Nx < 90" por limiar cruzado (comparação
-- estrita). A glicemia sai inteira, da maior para a menor. Sinal com todas as aferições ilegíveis sai "? - ?".
with aferidos as (
    select
        vitais.leito,
        vitais.codigo,
        vitais.posicao,
        vitais.minuto,
        vitais.valor,
        vitais.ilegivel,
        case
            when vitais.ilegivel then null
            when vitais.texto_lido[1] in ('<', '>') then {{ sinal_com_espaco('vitais.texto_lido') }}
            when sinais.casas = 1 then {{ numero_br('vitais.valor', 1) }}
            else {{ numero_br('vitais.valor', 0) }}
        end as texto
    from {{ ref('preparado_sinais_vitais') }} as vitais
    inner join {{ ref('preparado_plantao') }} as plantao
        on vitais.posicao between plantao.primeira_posicao_pedida and plantao.ultima_posicao_pedida
    inner join {{ ref('sinais_vitais') }} as sinais on sinais.codigo = vitais.codigo
),

cruzados as (
    select aferidos.leito, aferidos.codigo, limiares.ordem, count(*) || 'x ' || limiares.texto as flag
    from aferidos
    inner join {{ ref('limiares_dos_sinais_vitais') }} as limiares
        on limiares.codigo = aferidos.codigo
        and case limiares.operador
            when 'menor' then aferidos.valor < limiares.limite
            else aferidos.valor > limiares.limite
        end
    group by aferidos.leito, aferidos.codigo, limiares.ordem, limiares.texto
),

flags as (
    select leito, codigo, list(flag order by ordem) as flags
    from cruzados
    group by leito, codigo
),

resumo as (
    select
        leito,
        codigo,
        max(valor) as maximo,
        min(valor) as minimo,
        list(texto order by valor desc, posicao, minuto) filter (where not ilegivel) as textos,
        count(*) filter (where ilegivel) as ilegiveis
    from aferidos
    group by leito, codigo
)

select
    resumo.leito,
    resumo.codigo,
    resumo.maximo,
    resumo.minimo,
    case
        when resumo.textos is null then '?' || case when resumo.codigo = 'dx' then ' / ' else ' - ' end || '?'
        when resumo.codigo = 'dx' then array_to_string(resumo.textos, ' / ')
        else resumo.textos[1] || ' - ' || resumo.textos[-1]
    end as texto_do_valor,
    coalesce(flags.flags, []) as flags,
    resumo.ilegiveis
from resumo
left join flags on flags.leito = resumo.leito and flags.codigo = resumo.codigo
