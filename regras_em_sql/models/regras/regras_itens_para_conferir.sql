-- Leito × ordem: o Conferir da mensagem. Primeiro as dúvidas do leitor, depois os avisos que dependem do médico, por
-- prioridade, até o máximo por leito. O que já sai em Alertas não se repete aqui.
with candidatos as (
    select leito, 'duvida_do_leitor' as codigo, 0 as prioridade, ordem, texto
    from {{ ref('preparado_itens_para_conferir') }}
    union all
    select leito, codigo, prioridade, 0 as ordem, texto
    from {{ ref('regras_avisos') }}
    where depende_do_medico and not e_alerta and leito is not null
),

-- a divergência do rodapé tem lugar garantido ("divergência no rodapé 'Conferir'", CLAUDE.md), e o volume cortado pela hora do
-- escaneamento também, porque muda o BH: quem cede é o último item
escolhidos as (
    select *
    from candidatos
    qualify row_number() over (
        partition by leito
        order by codigo in ('rodape_diverge', 'balanco_depois_do_escaneamento') desc, prioridade, ordem, texto
    ) <= {{ parametro('maximo_para_conferir') }}
)

select leito, row_number() over (partition by leito order by prioridade, ordem, texto) as ordem, texto
from escolhidos
