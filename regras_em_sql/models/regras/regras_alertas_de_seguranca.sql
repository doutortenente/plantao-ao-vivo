-- Leito × alerta: os cruzamentos de segurança da prescrição e das bombas (checagens.py). Conta o item em uso e o "se
-- necessário"; o ACM, a princípio suspenso, só conta na alergia, porque pode ser dado; o suspenso, nunca. A alergia é
-- cruzada pela classe e, para valer também fora da seed farmacos, pelo próprio nome do remédio. A duplicidade só vê
-- fármaco da seed: o de fora dela sai no aviso farmaco_fora_da_tabela.
with prescritos as (
    select *, coalesce(try_cast(item as integer), 0) as lugar  -- bomba (sem número) antes da prescrição
    from {{ ref('preparado_farmacos_prescritos') }}
    where situacao in ('em_uso', 'se_necessario')
),

classes_da_alergia as (
    select leito, como_escrita, unnest(classes) as classe
    from {{ ref('preparado_alergias') }}
),

classes_de_risco as (
    select leito, como_escrita, classe, false as cruzada
    from classes_da_alergia
    union all
    select alergias.leito, alergias.como_escrita, cruzadas.classe_do_farmaco as classe, true as cruzada
    from classes_da_alergia as alergias
    inner join {{ ref('reacoes_cruzadas') }} as cruzadas on cruzadas.classe_da_alergia = alergias.classe
),

-- o que pode chegar ao paciente: o prescrito e a droga que corre na folha, mesmo sem diluição na prescrição
ao_alcance as (
    select leito, farmaco, nome, classe, true as prescrito
    from {{ ref('preparado_farmacos_prescritos') }}
    where situacao <> 'suspenso'
    union all
    select vazoes.leito, vazoes.droga as farmaco, vazoes.droga as nome, farmacos.classe, false as prescrito
    from {{ ref('preparado_vazoes') }} as vazoes
    left join {{ ref('farmacos') }} as farmacos on farmacos.farmaco = vazoes.droga
    where vazoes.ilegivel or vazoes.ml_por_hora > 0
),

alergias_ao_alcance as (
    select remedios.leito, remedios.farmaco, remedios.classe, remedios.prescrito, riscos.como_escrita, riscos.cruzada
    from ao_alcance as remedios
    inner join classes_de_risco as riscos
        on riscos.leito = remedios.leito
        and riscos.classe = remedios.classe
    union all
    -- o próprio remédio: marcado pelo leitor, ou escrito na alergia pelo genérico ou pela marca da prescrição
    select remedios.leito, remedios.farmaco, remedios.classe, remedios.prescrito, alergias.como_escrita, false as cruzada
    from ao_alcance as remedios
    inner join {{ ref('preparado_alergias') }} as alergias
        on alergias.leito = remedios.leito
        and (
            list_contains(alergias.farmacos, remedios.farmaco)
            or {{ contem_o_nome('alergias.como_escrita', 'remedios.farmaco') }}
            or {{ contem_o_nome("remedios.nome || ' ' || remedios.farmaco", 'alergias.como_escrita') }}
        )
),

-- um alerta por fármaco, com todas as alergias escritas que o cobrem; a do remédio ou da classe dele vence a cruzada
alergias_prescritas as (
    select
        leito,
        farmaco,
        classe,
        cruzada,
        bool_or(prescrito) as prescrito,
        string_agg(distinct como_escrita, ', ' order by como_escrita) as escritas
    from alergias_ao_alcance
    group by leito, farmaco, classe, cruzada
    qualify row_number() over (partition by leito, farmaco order by cruzada) = 1
),

-- só leito com prescrição lida: na admissão não há o que cruzar
sem_profilaxia_de_tev as (
    select leito
    from {{ ref('preparado_pacientes') }}
    where
        leito in (select leito from {{ ref('preparado_prescricao') }})
        and coalesce(trim(justificativa_sem_tev), '') = ''
        and leito not in (select leito from prescritos where classe = 'anticoagulante' and tipo <> 'heparina_de_selo')
        and leito not in (
            select leito
            from {{ ref('preparado_prescricao') }}
            where tipo = 'profilaxia_mecanica' and situacao in ('em_uso', 'se_necessario')
        )
),

por_farmaco as (
    select leito, farmaco, classe, count(distinct item) as itens, min(lugar) as lugar
    from prescritos
    where classe is not null
    group by leito, farmaco, classe
),

da_mesma_classe as (
    select leito, classe, string_agg(farmaco, ', ' order by lugar, farmaco) as farmacos
    from por_farmaco
    where classe in ('ibp', 'anticoagulante')
    group by leito, classe
    having count(*) > 1
),

alertas as (
    select
        leito,
        1 as grupo,
        'alergia a ' || escritas || ' e ' || farmaco
        || case when prescrito then ' prescrito' else ' em bomba na folha' end
        || case
            when cruzada then ': reação cruzada possível, conferir a reação prévia'
            else ' (' || coalesce(classe, 'mesmo remédio') || ')'
        end as texto
    from alergias_prescritas
    union all
    select leito, 2 as grupo, 'sem profilaxia de TEV nem anticoagulação prescrita, e o plano não diz por quê' as texto
    from sem_profilaxia_de_tev
    union all
    select leito, 3 as grupo, farmaco || ' aparece em ' || itens || ' itens da prescrição' as texto
    from por_farmaco
    where itens > 1
    union all
    select
        leito,
        4 as grupo,
        'dois ' || case classe when 'ibp' then 'IBP' else classe end || ' prescritos (' || farmacos || ')' as texto
    from da_mesma_classe
    union all
    select distinct
        suspensoes.leito,
        5 as grupo,
        'o plano anterior mandou suspender ' || suspensoes.farmaco || ' e ele continua na prescrição' as texto
    from {{ ref('preparado_suspensoes') }} as suspensoes
    inner join prescritos on prescritos.leito = suspensoes.leito and prescritos.farmaco = suspensoes.farmaco
)

select
    leito,
    row_number() over (partition by leito order by grupo, texto) as ordem,
    'ALERTA: ' || texto as texto
from alertas
