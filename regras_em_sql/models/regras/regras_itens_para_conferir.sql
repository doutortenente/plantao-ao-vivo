-- Leito × ordem: o Conferir da mensagem. Primeiro as dúvidas do leitor, depois os avisos que dependem do médico, por
-- prioridade, até o máximo por leito. O que já sai em Alertas não se repete aqui.
with candidatos as (
    select leito, 0 as prioridade, ordem, texto
    from {{ ref('preparado_itens_para_conferir') }}
    union all
    select leito, prioridade, 0 as ordem, texto
    from {{ ref('regras_avisos') }}
    where depende_do_medico and not e_alerta and leito is not null
)

select leito, row_number() over (partition by leito order by prioridade, ordem, texto) as ordem, texto
from candidatos
qualify row_number() over (partition by leito order by prioridade, ordem, texto) <= {{ parametro('maximo_para_conferir') }}
