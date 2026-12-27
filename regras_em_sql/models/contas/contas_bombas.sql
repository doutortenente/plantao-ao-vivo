-- Leito × droga: concentração pela diluição prescrita, vazões da folha e dose de cada uma (contas do app
-- calculadoras-uti, bic.py). Vazão ilegível fica fora da sequência. ultima_dose é a que corre agora, a da ficha;
-- maior_dose é a do pico, a dos alertas. Já arredondadas: sem_zeros(numero_br(x, 3)) escreve qualquer uma delas.
with bolsas as (
    select
        bombas.leito,
        bombas.droga,
        bombas.nome_na_prescricao,
        drogas.nome,
        drogas.grupo,
        drogas.ordem,
        drogas.unidade_da_concentracao,
        drogas.unidade_da_dose,
        contains(drogas.unidade_da_dose, '/kg/') as por_kg,
        ends_with(drogas.unidade_da_dose, '/min') as por_minuto,
        bombas.ampolas * coalesce(bombas.miligramas_por_ampola, drogas.mg_por_ampola) as massa,
        case
            when bombas.volume_final_ml > 0 then bombas.volume_final_ml
            else bombas.ampolas * coalesce(bombas.mililitros_por_ampola, drogas.ml_por_ampola)
                + coalesce(bombas.diluente_ml, 0)
        end as volume_ml,
        (
            select max(marcas.marca)
            from {{ ref('marcas_das_bombas') }} as marcas
            where marcas.droga = bombas.droga
                and list_contains(
                    regexp_extract_all({{ sem_acento('bombas.nome_na_prescricao') }}, '[a-z0-9]+'), marcas.marca)
        ) as marca
    from {{ ref('preparado_bombas') }} as bombas
    inner join {{ ref('drogas_em_bomba') }} as drogas on drogas.droga = bombas.droga
),

concentradas as (
    select
        *,
        massa / volume_ml * case when unidade_da_concentracao = 'mcg/ml' then 1000 else 1 end as por_ml
    from bolsas
),

mudancas as (
    select leito, droga, posicao, ml_por_hora
    from {{ ref('preparado_vazoes') }}
    where not ilegivel
    qualify ml_por_hora is distinct from lag(ml_por_hora) over (partition by leito, droga order by posicao)
),

doses as (
    select
        mudancas.leito,
        mudancas.droga,
        mudancas.posicao,
        mudancas.ml_por_hora,
        concentradas.por_ml * mudancas.ml_por_hora
            / case when concentradas.por_kg then paciente.peso_kg else 1 end
            / case when concentradas.por_minuto then 60 else 1 end as dose,
        concentradas.unidade_da_dose,
        concentradas.por_kg
    from mudancas
    inner join concentradas on concentradas.leito = mudancas.leito and concentradas.droga = mudancas.droga
    inner join {{ ref('contas_paciente') }} as paciente on paciente.leito = mudancas.leito
),

arredondadas as (
    select
        * replace (
            case
                when unidade_da_dose = 'UI/min' then {{ meio_para_cima('dose', 3) }}
                when por_kg then {{ meio_para_cima('dose', 2) }}
                else {{ meio_para_cima('dose', 1) }}
            end as dose
        )
    from doses
),

sequencias as (
    select
        leito,
        droga,
        string_agg({{ sem_zeros(numero_br('ml_por_hora', 1)) }}, ' => ' order by posicao) as vazoes,
        string_agg({{ sem_zeros(numero_br('dose', 3)) }}, ' => ' order by posicao) as doses,
        arg_max(ml_por_hora, posicao) as ultima_vazao,
        arg_max(dose, posicao) as ultima_dose,
        max(dose) as maior_dose
    from arredondadas
    group by leito, droga
),

ilegiveis as (
    select leito, droga, count(*) as vazoes_ilegiveis
    from {{ ref('preparado_vazoes') }}
    where ilegivel
    group by leito, droga
)

select
    concentradas.leito,
    concentradas.droga,
    concentradas.grupo,
    concentradas.ordem,
    concentradas.nome,
    concentradas.nome_na_prescricao,
    coalesce(upper(concentradas.marca[1]) || concentradas.marca[2:], concentradas.nome) as nome_na_ficha,
    {{ sem_zeros(numero_br('concentradas.massa', 2)) }}
        || case when concentradas.unidade_da_concentracao = 'UI/ml' then ' UI/' else ' mg/' end
        || {{ sem_zeros(numero_br('concentradas.volume_ml', 1)) }} || ' ml' as diluicao,
    {{ sem_zeros(numero_br('concentradas.por_ml', 2)) }} || ' ' || concentradas.unidade_da_concentracao as concentracao,
    sequencias.vazoes,
    sequencias.doses,
    concentradas.unidade_da_dose,
    sequencias.ultima_vazao,
    sequencias.ultima_dose,
    sequencias.maior_dose,
    sequencias.leito is null as sem_vazao,
    sequencias.leito is not null and sequencias.ultima_dose is null as sem_peso,
    coalesce(ilegiveis.vazoes_ilegiveis, 0) as vazoes_ilegiveis
from concentradas
left join sequencias on sequencias.leito = concentradas.leito and sequencias.droga = concentradas.droga
left join ilegiveis on ilegiveis.leito = concentradas.leito and ilegiveis.droga = concentradas.droga
