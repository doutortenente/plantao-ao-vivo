-- Leito × droga: concentração pela diluição prescrita, vazões da folha e dose de cada uma (contas do app
-- calculadoras-uti, bic.py). Vazão ilegível fica fora da sequência. ultima_dose é a que corre agora, a da ficha;
-- maior_dose é a do pico, a dos alertas. Já arredondadas: sem_zeros(numero_br(x, 3)) escreve qualquer uma delas.
-- Droga com mais de uma diluição prescrita fica numa linha só, com todas escritas; se a concentração não é a mesma, a
-- dose sai nula, porque a folha não diz qual bolsa corria em cada hora.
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
        massa / volume_ml * case when unidade_da_concentracao = 'mcg/ml' then 1000 else 1 end as por_ml,
        {{ sem_zeros(numero_br('massa', 2)) }}
            || case when unidade_da_concentracao = 'UI/ml' then ' UI/' else ' mg/' end
            || {{ sem_zeros(numero_br('volume_ml', 1)) }} || ' ml' as diluicao,
        {{ sem_zeros(numero_br('por_ml', 2)) }} || ' ' || unidade_da_concentracao as concentracao,
        row_number() over (partition by leito, droga, massa, volume_ml order by nome_na_prescricao) = 1 as distinta
    from bolsas
),

por_droga as (
    select
        leito,
        droga,
        nome,
        grupo,
        ordem,
        unidade_da_dose,
        por_kg,
        por_minuto,
        string_agg(distinct nome_na_prescricao, ' / ' order by nome_na_prescricao) as nome_na_prescricao,
        max(marca) as marca,
        count(*) as diluicoes_prescritas,
        min(por_ml) = max(por_ml) as concentracao_unica,
        string_agg(diluicao, ' ou ' order by por_ml, volume_ml) filter (where distinta) as diluicao,
        case
            when concentracao_unica then min(concentracao)
            else string_agg(concentracao, ' ou ' order by por_ml, volume_ml) filter (where distinta)
        end as concentracao,
        case when concentracao_unica then min(por_ml) end as por_ml
    from concentradas
    group by leito, droga, nome, grupo, ordem, unidade_da_dose, por_kg, por_minuto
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
        por_droga.por_ml * mudancas.ml_por_hora
            / case when por_droga.por_kg then paciente.peso_kg else 1 end
            / case when por_droga.por_minuto then 60 else 1 end as dose,
        por_droga.unidade_da_dose,
        por_droga.por_kg
    from mudancas
    inner join por_droga on por_droga.leito = mudancas.leito and por_droga.droga = mudancas.droga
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
    por_droga.leito,
    por_droga.droga,
    por_droga.grupo,
    por_droga.ordem,
    por_droga.nome,
    por_droga.nome_na_prescricao,
    coalesce(upper(por_droga.marca[1]) || por_droga.marca[2:], por_droga.nome) as nome_na_ficha,
    por_droga.diluicao,
    por_droga.concentracao,
    por_droga.diluicoes_prescritas,
    por_droga.concentracao_unica,
    sequencias.vazoes,
    sequencias.doses,
    por_droga.unidade_da_dose,
    sequencias.ultima_vazao,
    sequencias.ultima_dose,
    sequencias.maior_dose,
    sequencias.leito is null as sem_vazao,
    sequencias.leito is not null and sequencias.ultima_dose is null and por_droga.concentracao_unica as sem_peso,
    coalesce(ilegiveis.vazoes_ilegiveis, 0) as vazoes_ilegiveis
from por_droga
left join sequencias on sequencias.leito = por_droga.leito and sequencias.droga = por_droga.droga
left join ilegiveis on ilegiveis.leito = por_droga.leito and ilegiveis.droga = por_droga.droga
