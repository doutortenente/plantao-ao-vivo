-- Leito × seção da evolução com alguma linha diferente da última entrega registrada deste plantão. `linhas`: a linha
-- trocada conta uma vez, a que só entrou ou só saiu também. Sem entrega registrada, nenhuma linha.
with entregues as (
    select leito, secao, texto
    from {{ source('bruto', 'textos_entregues') }}
    where chave_plantao = '{{ var("chave_plantao") }}' and tipo = 'evolucao'
),

atuais as (
    select leito, secao, texto
    from {{ ref('documento_textos_finais') }}
    where documento = 'evolucao'
),

entraram as (
    select * from atuais
    except all
    select * from entregues
),

sairam as (
    select * from entregues
    except all
    select * from atuais
),

contadas as (
    select leito, secao, 1 as entrou, 0 as saiu from entraram
    union all
    select leito, secao, 0, 1 from sairam
)

select leito, secao, greatest(sum(entrou), sum(saiu)) as linhas
from contadas
where exists (select 1 from entregues)
group by leito, secao
