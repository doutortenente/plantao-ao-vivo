-- Leito × droga: dose do pico acima do teto do app (alerta) ou, sem passar do teto, acima do limite de
-- avisos_de_dose_em_bomba. O que não é alerta (vasopressina de resgate) sai sem "ALERTA:".
with doses as (
    select
        bombas.leito,
        bombas.droga,
        bombas.maior_dose,
        bombas.nome || ' ' || {{ sem_zeros(numero_br('bombas.maior_dose', 3)) }} || ' ' || bombas.unidade_da_dose as dose,
        drogas.teto,
        drogas.fonte_do_teto,
        coalesce(bombas.maior_dose > drogas.teto, false) as acima_do_teto
    from {{ ref('contas_bombas') }} as bombas
    inner join {{ ref('drogas_em_bomba') }} as drogas on drogas.droga = bombas.droga
)

select
    leito,
    droga,
    'alerta' as efeito,
    'ALERTA: ' || dose || ' acima do teto de ' || {{ sem_zeros(numero_br('teto', 3)) }} || ' (' || fonte_do_teto
        || '): conferir diluição e vazão' as texto
from doses
where acima_do_teto
union all
select
    doses.leito,
    doses.droga,
    avisos.efeito,
    case when avisos.efeito = 'alerta' then 'ALERTA: ' else '' end || doses.dose || ': ' || avisos.texto as texto
from doses
inner join {{ ref('avisos_de_dose_em_bomba') }} as avisos
    on avisos.droga = doses.droga
    and doses.maior_dose > avisos.limite
where not doses.acima_do_teto
