-- Leito × alerta da rodada, sem repetir, na ordem da mensagem: segurança, dose, aviso que é alerta e o que o leitor
-- escreveu. `ja_dado`: a última entrega registrada deste mesmo plantão já disse. Plantão novo não tem entrega, e tudo é novo.
with alertas as (
    select 1 as grupo, leito, ordem, texto
    from {{ ref('regras_alertas_de_seguranca') }}
    union all
    select 2, leito, 0, texto
    from {{ ref('regras_alertas_de_dose') }}
    where efeito = 'alerta'
    union all
    select 3, leito, prioridade, texto
    from {{ ref('regras_avisos') }}
    where e_alerta
    union all
    select 4, leito, ordem, texto
    from {{ ref('preparado_alertas_do_plantao') }}
),

sem_repetir as (
    select grupo, leito, ordem, regexp_replace(trim(texto), '^ALERTA: ', '') as frase
    from alertas
    qualify row_number() over (partition by leito, frase order by grupo, ordem) = 1
)

select
    row_number() over (order by grupo, leito, ordem, frase) as ordem,
    leito,
    frase as texto,
    exists (
        select 1
        from {{ source('bruto', 'textos_entregues') }} as entregues
        where
            entregues.chave_plantao = '{{ var("chave_plantao") }}'
            and entregues.tipo = 'alerta'
            and entregues.leito = sem_repetir.leito
            and entregues.texto = sem_repetir.frase
    ) as ja_dado
from sem_repetir
