-- Débito urinário médio da janela do balanço, em ml/kg/h, e o estágio KDIGO por ele. O estágio sai do número já
-- arredondado, o que aparece no documento, para não sair "0,50 [KDIGO 2]". Em diálise não há estágio. Com buraco no balanço
-- não há débito: a diurese das horas em branco pode não ter sido medida ou estar somada na célula seguinte.
with horas_do_balanco as (
    select leito, buracos, case when completa then 24 else fim - inicio end as horas
    from {{ ref('contas_janela') }}
    where parte = 'balanco'
),

debitos as (
    select
        balanco.leito,
        paciente.em_dialise,
        janela.horas,
        case
            when balanco.diurese > 0 and balanco.diurese_ilegiveis = 0 and janela.buracos is null
                then {{ arredondar('balanco.diurese / janela.horas / paciente.peso_kg', 2) }}
        end as debito
    from {{ ref('contas_balanco') }} as balanco
    inner join horas_do_balanco as janela on janela.leito = balanco.leito
    inner join {{ ref('contas_paciente') }} as paciente on paciente.leito = balanco.leito
)

select
    debitos.leito,
    debitos.horas,
    debitos.debito,
    max(degraus.estagio) as kdigo
from debitos
left join {{ ref('degraus_do_kdigo') }} as degraus
    on not debitos.em_dialise
    and debitos.horas >= degraus.horas_minimas
    and debitos.debito < degraus.limite
group by debitos.leito, debitos.horas, debitos.debito
