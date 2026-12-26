with medidas as (
    unpivot (select leito, peso_kg, altura_cm from {{ ref('preparado_pacientes') }})
    on peso_kg, altura_cm
    into name grandeza value valor
)

select
    medidas.leito,
    medidas.grandeza,
    'L' || medidas.leito || ': ' || medidas.grandeza || ' tem de ser número de ' || {{ numero_br('faixas.minimo') }}
        || ' a ' || {{ numero_br('faixas.maximo') }} || ' (veio ' || {{ numero_br('medidas.valor') }} || ')' as mensagem
from medidas
inner join {{ ref('faixas_plausiveis') }} as faixas
    on faixas.grandeza = medidas.grandeza
    and faixas.efeito = 'erro'
where medidas.valor not between faixas.minimo and faixas.maximo
