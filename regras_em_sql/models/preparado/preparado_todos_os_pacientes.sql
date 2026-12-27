-- Plantão × leito, com todos os plantões do banco: é o que liga exame antigo ao paciente, mesmo em outro leito.
-- chave_paciente é a mesma para quem tem atendimento ou prontuário em comum, direto ou por uma leitura que traz os dois: o
-- atendimento reaberto no meio da internação muda de número, e o prontuário fica. Sem número nenhum, vale o nome.
with recursive lidos as (
    select
        pacientes.*,
        plantoes.data as data_do_plantao,
        plantoes.turno as turno_do_plantao,
        'atendimento ' || pacientes.numero_de_atendimento as atendimento,
        'prontuario ' || pacientes.prontuario as do_prontuario
    from {{ linhas_da_ultima_carga('pacientes', todos_os_plantoes=true) }} as pacientes
    inner join {{ source('bruto', 'plantoes') }} as plantoes on plantoes.chave_plantao = pacientes.chave_plantao
),

ligacoes (numero, ligado) as (
    select atendimento, do_prontuario from lidos where atendimento is not null and do_prontuario is not null
    union
    select do_prontuario, atendimento from lidos where atendimento is not null and do_prontuario is not null
),

alcance (numero, ligado) as (
    select numero, numero from ligacoes
    union
    select alcance.numero, ligacoes.ligado
    from alcance
    inner join ligacoes on ligacoes.numero = alcance.ligado
),

chaves as (
    select numero, min(ligado) as chave_paciente
    from alcance
    group by numero
)

select
    lidos.chave_plantao,
    lidos.data_do_plantao,
    lidos.turno_do_plantao,
    lidos.leito,
    coalesce(
        chaves.chave_paciente, lidos.atendimento, lidos.do_prontuario, 'nome ' || {{ sem_acento('lidos.nome') }}
    ) as chave_paciente,
    lidos.numero_de_atendimento,
    lidos.prontuario,
    lidos.nome,
    lidos.idade_anos,
    lidos.sexo,
    lidos.internado_em,
    lidos.admitido_na_uti_em,
    {{ numero_lido('lidos.peso_kg') }} as peso_kg,
    {{ numero_lido('lidos.altura_cm') }} as altura_cm,
    lidos.suporte_de_o2,
    lidos.tipo_de_suporte,
    lidos.dieta,
    lidos.evacuacao,
    cast(lidos.folha_escaneada_em as timestamp) as folha_escaneada_em,
    lidos.leito_na_folha,
    lidos.leito_na_prescricao,
    lidos.leito_na_evolucao_anterior,
    lidos.justificativa_sem_tev,
    cast(lidos.exames_a_mais_na_evolucao as varchar[]) as exames_a_mais_na_evolucao,
    cast(lidos.documentos as varchar[]) as documentos,
    lidos.fonte,
    lidos.pagina
from lidos
left join chaves on chaves.numero = coalesce(lidos.atendimento, lidos.do_prontuario)
