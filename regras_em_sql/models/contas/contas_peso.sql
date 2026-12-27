-- Peso predito (ARDSNet) e volume corrente de 6 a 8 ml/kg, só para quem está em VM; sem altura ou sexo, nulos.
with preditos as (
    select
        leito,
        case
            when em_vm then
                case sexo
                    when 'M' then {{ parametro('base_do_peso_predito_m') }}
                    when 'F' then {{ parametro('base_do_peso_predito_f') }}
                end
                + {{ parametro('peso_predito_por_cm') }} * (altura_cm - {{ parametro('altura_de_referencia_cm') }})
        end as peso_predito
    from {{ ref('contas_paciente') }}
)

select
    leito,
    peso_predito,
    cast(round({{ parametro('vc_minimo') }} * peso_predito) as integer) as vc_minimo,
    cast(round({{ parametro('vc_maximo') }} * peso_predito) as integer) as vc_maximo
from preditos
