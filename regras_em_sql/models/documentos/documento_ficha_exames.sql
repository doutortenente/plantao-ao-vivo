-- Leito × linha do LABORATÓRIO da ficha: a série de 72 h e, por último, o clearance de creatinina.
with linhas as (
    select leito, 1 as bloco, linha, texto
    from {{ ref('contas_linhas_de_exames_da_ficha') }}
    union all
    select leito, 2, 1, 'ClCr ' || clearance || ' ml/min (Cockcroft-Gault)'
    from {{ ref('contas_clearance_de_creatinina') }}
    where clearance is not null
)

select
    leito,
    row_number() over (partition by leito order by bloco, linha) as ordem,
    [{{ parte('texto') }}] as partes
from linhas
where leito in (select leito from {{ ref('documento_ficha_cabecalho') }})
