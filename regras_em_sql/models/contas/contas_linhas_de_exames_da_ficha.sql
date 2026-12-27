-- Leito × linha da coluna LABORATÓRIO: do primeiro ao último exame, cada um leva o seguinte para a mesma linha quando os
-- dois são par (pares_de_exames_da_ficha) e a linha cabe na coluna em corpo 10; senão, fica um por linha.
with recursive itens as (
    select leito, rotulo, rotulo || ' ' || serie as texto, row_number() over (partition by leito order by ordem) as posicao
    from {{ ref('contas_exames_72h') }}
),

encaixes as (
    select
        item.leito,
        item.posicao,
        item.texto,
        case
            when pares.primeiro is not null
                and length(item.texto || '   |   ' || seguinte.texto) * 10 * {{ parametro('cm_por_caractere_por_ponto') }}
                    <= {{ parametro('largura_da_linha_de_exames_cm') }}
                then item.texto || '   |   ' || seguinte.texto
        end as texto_do_par
    from itens as item
    left join itens as seguinte on seguinte.leito = item.leito and seguinte.posicao = item.posicao + 1
    left join {{ ref('pares_de_exames_da_ficha') }} as pares
        on pares.primeiro = item.rotulo
        and pares.segundo = seguinte.rotulo
),

linhas as (
    select
        leito,
        1 as linha,
        coalesce(texto_do_par, texto) as texto,
        posicao + case when texto_do_par is null then 1 else 2 end as proxima_posicao
    from encaixes
    where posicao = 1
    union all
    select
        encaixes.leito,
        linhas.linha + 1 as linha,
        coalesce(encaixes.texto_do_par, encaixes.texto) as texto,
        encaixes.posicao + case when encaixes.texto_do_par is null then 1 else 2 end as proxima_posicao
    from linhas
    inner join encaixes on encaixes.leito = linhas.leito and encaixes.posicao = linhas.proxima_posicao
)

select leito, linha, texto
from linhas
