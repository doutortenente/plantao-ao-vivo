-- Leito × aviso. O que depende do médico vai para o Conferir, por prioridade; o resto é para o Claude resolver antes de
-- entregar. Aviso dos arquivos da entrada não é de um leito: leito nulo. Textos de build_passagem.py, bic.py,
-- validar.py, preparar.py, labs.py e montar_resposta.js.
with plantao as (
    select * from {{ ref('preparado_plantao') }}
),

-- prioridade: primeiro o que muda conduta, depois o que muda uma conta, por fim o que só falta. A ordem é do Claude; os
-- três de prioridade 4 valem o mesmo e saem em ordem alfabética.
codigos (codigo, depende_do_medico, e_alerta, prioridade) as (
    values
    ('janela_sem_comeco', true, true, 1),
    ('alergia_diverge', true, false, 2),
    ('alergia_sem_registro', true, false, 3),
    ('dose_em_bomba_alta', true, false, 4),
    ('bomba_sem_diluicao', true, false, 4),
    ('bomba_com_duas_diluicoes', true, false, 4),
    ('exame_fora_do_texto_do_laudo', true, false, 5),
    ('exame_em_outra_escala', true, false, 6),
    ('vital_fora_da_faixa', true, false, 7),
    ('balanco_fora_da_faixa', true, false, 8),
    ('antibiotico_inicio_diverge', true, false, 9),
    ('antibiotico_inicio_depois', true, false, 10),
    ('antibiotico_ha_muito_tempo', true, false, 11),
    ('bomba_sem_vazao', true, false, 12),
    ('bomba_vazao_ilegivel', true, false, 13),
    ('bomba_sem_peso', true, false, 14),
    ('diurese_ilegivel', true, false, 15),
    ('diurese_zero', true, false, 16),
    ('balanco_ilegivel', true, false, 17),
    ('rodape_diverge', true, false, 18),
    ('exame_sem_coleta_recente', true, false, 19),
    ('exame_nenhum', true, false, 20),
    ('gaso_sem_hora', true, false, 21),
    ('site_sem_laudo', true, false, 22),
    ('site_sem_pdf', true, false, 23),
    ('vital_ilegivel', true, false, 24),
    ('duvida_no_texto', true, false, 25),
    ('uti_implausivel', true, false, 26),
    ('vm_sem_altura', true, false, 27),
    ('leito_diverge', false, false, 40),
    ('entrada_sem_tipo', false, false, 41),
    ('entrada_faltando', false, false, 42),
    ('entrada_paginas_impares', false, false, 43),
    ('entrada_pares_diferentes', false, false, 44),
    ('janela_sem_fim', false, false, 45),
    ('janela_com_falha', false, false, 46),
    ('farmaco_fora_da_tabela', false, false, 47),
    ('balanco_reclassificado', false, false, 48),
    ('balanco_fora_do_dicionario', false, false, 49),
    ('balanco_sem_volume', false, false, 50),
    ('rodape_ilegivel', false, false, 51),
    ('clearance_dialise', false, false, 52),
    ('clearance_cr_subindo', false, false, 53),
    ('clearance_imc', false, false, 54),
    ('exame_com_unidade_diferente', false, false, 55),
    ('exame_fora_da_tabela', false, false, 56),
    ('pendencia_antiga', false, false, 57),
    ('profilaxia_sem_tev_lamg', false, false, 58),
    ('sonda_sem_agua', false, false, 59),
    ('impressao_com_seta', false, false, 60),
    ('plano_sem_profilaxias', false, false, 61),
    ('plano_com_menos_temas', false, false, 62),
    ('pendencias_fora_de_3_a_7', false, false, 63),
    ('alertas_demais', false, false, 64)
),

-- sinais vitais e janela
aferidos as (
    select vitais.*, sinais.rotulo
    from {{ ref('preparado_sinais_vitais') }} as vitais
    inner join plantao on vitais.posicao between plantao.primeira_posicao_pedida and plantao.ultima_posicao_pedida
    inner join {{ ref('sinais_vitais') }} as sinais on sinais.codigo = vitais.codigo
),

faixas as (
    select
        grandeza,
        minimo,
        maximo,
        ': fora da faixa plausível (' || {{ numero_br('minimo') }} || ' a ' || {{ numero_br('maximo') }}
        || '), conferir na folha' as fora_da_faixa
    from {{ ref('faixas_plausiveis') }}
    where efeito = 'aviso'
),

-- a aferição de um leito é a das horas de PAS, PAM ou FC; sem nenhuma das três, a de qualquer sinal
horas_aferidas as (
    select distinct leito, posicao
    from (
        select
            leito,
            posicao,
            codigo in ('pas', 'pam', 'fc') as principal,
            bool_or(codigo in ('pas', 'pam', 'fc')) over (partition by leito) as tem_principal
        from aferidos
    )
    where principal or not tem_principal
),

-- a folha é de 2 em 2 h, das 07 às 05: posições pares. Quem só tem hora par (08, 10…) não é conferido
horas_que_faltam as (
    select
        janela.leito,
        string_agg({{ hora_da_posicao('da_folha.posicao') }} || ' h', ', ' order by da_folha.posicao) as horas
    from {{ ref('contas_janela') }} as janela
    cross join (select unnest(range(0, 24, 2)) as posicao) as da_folha
    left join horas_aferidas
        on horas_aferidas.leito = janela.leito
        and horas_aferidas.posicao = da_folha.posicao
    where
        janela.parte = 'vitais'
        and janela.completa
        and horas_aferidas.leito is null
        and janela.leito in (select leito from horas_aferidas where posicao % 2 = 0)
    group by janela.leito
),

janelas_parciais as (
    select
        janela.leito,
        janela.inicio,
        janela.fim,
        janela.rotulo_da_janela,
        janela.inicio > {{ parametro('posicao_maxima_do_inicio_de_24h') }} as sem_comeco,
        {{ hora_da_posicao('janela.inicio') }} as primeira_hora,
        {{ hora_da_posicao('janela.fim') }} as ultima_hora
    from {{ ref('contas_janela') }} as janela
    inner join plantao on plantao.janela_pedida = '24h'
    where janela.parte = 'vitais' and janela.inicio is not null and not janela.completa
),

dos_vitais as (
    select
        leito,
        'vital_ilegivel' as codigo,
        rotulo || ': ' || count(*) || ' aferição(ões) ilegível(is) fora do Máx - Mín ('
        || string_agg({{ hora_da_posicao('posicao') }} || ' h', ', ' order by posicao) || ')' as texto
    from aferidos
    where ilegivel
    group by leito, rotulo
    union all
    select aferidos.leito, 'vital_fora_da_faixa', aferidos.rotulo || ' ' || aferidos.texto_lido || faixas.fora_da_faixa
    from aferidos
    inner join faixas on faixas.grandeza = aferidos.codigo
    where aferidos.valor < faixas.minimo or aferidos.valor > faixas.maximo
    union all
    select leito, 'janela_com_falha', 'janela 24 h com aferição faltando às ' || horas
    from horas_que_faltam
    union all
    select
        leito,
        'janela_sem_comeco',
        'ALERTA: janela pedida é 24 h, mas só há dados de ' || primeira_hora || ' a ' || ultima_hora || ' h ('
        || case when inicio >= 12 then 'faltou o diurno' else 'faltou o começo do diurno' end
        || '): o título saiu ' || rotulo_da_janela
    from janelas_parciais
    where sem_comeco
    union all
    select
        leito,
        'janela_sem_fim',
        'janela real ' || rotulo_da_janela || ': a folha não tem dados depois das ' || ultima_hora || ' h ('
        || case when fim <= 12 then 'faltou o noturno' else 'faltou o fim do noturno' end || ')'
    from janelas_parciais
    where not sem_comeco
),

-- balanço, débito e peso
rodapes as (
    select
        rodape.leito,
        unnest([
            struct_pack(
                nome := 'Ganhos', lido := rodape.ganhos_lido, na_folha := rodape.ganhos_ml, nas_celulas := balanco.ganhos),
            struct_pack(
                nome := 'Perdas', lido := rodape.perdas_lido, na_folha := rodape.perdas_ml, nas_celulas := balanco.perdas),
            struct_pack(
                nome := 'Diurese', lido := rodape.diurese_lido, na_folha := rodape.diurese_ml,
                nas_celulas := balanco.diurese),
            struct_pack(nome := 'BH', lido := rodape.bh_lido, na_folha := rodape.bh_ml, nas_celulas := balanco.bh)
        ]) as total
    from {{ ref('preparado_rodape_do_balanco') }} as rodape
    left join {{ ref('contas_balanco') }} as balanco on balanco.leito = rodape.leito
),

do_balanco as (
    select distinct
        leito,
        'balanco_reclassificado' as codigo,
        'RECLASSIFICADO: ''' || item || ''' veio como ' || lado_lido || ', é ' || lado || ' — corrigido' as texto
    from {{ ref('preparado_balanco') }}
    where reclassificado
    union all
    select
        leito,
        'balanco_fora_do_dicionario',
        '''' || item || ''' fora do dicionário: somado como ' || lado || ', a coluna em que está na folha'
    from {{ ref('contas_itens_do_balanco') }}
    where not no_dicionario
    union all
    select
        leito,
        'balanco_ilegivel',
        '''' || item || ''': ' || ilegiveis || ' célula(s) ilegível(is) — soma pode estar subestimada'
    from {{ ref('contas_itens_do_balanco') }}
    where ilegiveis > 0
    union all
    select leito, 'balanco_sem_volume', '''' || item || ''' sem volume legível — fora da conta'
    from {{ ref('contas_itens_do_balanco') }}
    where soma_ml is null
    union all
    select balanco.leito, 'balanco_fora_da_faixa', balanco.nome || ' ' || {{ numero_br('balanco.ml') }} || faixas.fora_da_faixa
    from (
        select leito, 'diurese' as grandeza, 'Diurese' as nome, diurese as ml from {{ ref('contas_balanco') }}
        union all
        select leito, 'bh' as grandeza, 'BH' as nome, bh as ml from {{ ref('contas_balanco') }}
    ) as balanco
    inner join faixas on faixas.grandeza = balanco.grandeza
    where balanco.ml < faixas.minimo or balanco.ml > faixas.maximo
    union all
    select
        leito,
        'rodape_diverge',
        'CONFERÊNCIA — ' || total.nome || ': folha diz ' || {{ numero_br('total.na_folha') }} || ', células somam '
        || {{ numero_br('coalesce(total.nas_celulas, 0)') }}
    from rodapes
    where abs(coalesce(total.nas_celulas, 0) - total.na_folha) > {{ parametro('tolerancia_do_rodape_ml') }}
    union all
    select leito, 'rodape_ilegivel', 'CONFERÊNCIA — ' || total.nome || ': rodapé ilegível ("' || total.lido || '"), não conferido'
    from rodapes
    where total.lido is not null and total.na_folha is null
),

-- sem peso não há débito nem conta de peso: nada disto se avisa
do_peso as (
    select
        balanco.leito,
        case when balanco.diurese_ilegiveis > 0 then 'diurese_ilegivel' else 'diurese_zero' end as codigo,
        case
            when balanco.diurese_ilegiveis > 0
                then 'débito urinário em ml/kg/h não calculado: diurese com célula ilegível (a soma sairia subestimada)'
            else 'diurese 0 ml: confirmar se é anúria (SVD) ou diurese não quantificada (fralda); '
                || 'KDIGO pelo débito não calculado'
        end as texto
    from {{ ref('contas_balanco') }} as balanco
    inner join {{ ref('contas_paciente') }} as paciente on paciente.leito = balanco.leito
    where paciente.peso_kg is not null and (balanco.diurese_ilegiveis > 0 or balanco.diurese <= 0)
    union all
    select leito, 'vm_sem_altura', 'em VM sem `altura_cm`: peso predito e VC alvo (6 - 8 ml/kg) não calculados'
    from {{ ref('contas_paciente') }}
    where em_vm and peso_kg is not null and altura_cm is null
),

-- vazão zero não é droga correndo; vazão ilegível pode ser
correndo_sem_diluicao as (
    select
        vazoes.leito,
        drogas.nome,
        {{ hora_da_posicao('min(vazoes.posicao)') }} as primeira,
        {{ hora_da_posicao('max(vazoes.posicao)') }} as ultima
    from {{ ref('preparado_vazoes') }} as vazoes
    inner join {{ ref('drogas_em_bomba') }} as drogas on drogas.droga = vazoes.droga
    left join {{ ref('contas_bombas') }} as bombas on bombas.leito = vazoes.leito and bombas.droga = vazoes.droga
    where bombas.leito is null and (vazoes.ilegivel or vazoes.ml_por_hora > 0)
    group by vazoes.leito, drogas.nome
),

das_bombas as (
    select leito, 'bomba_sem_vazao' as codigo, nome || ': sem vazão na folha' as texto
    from {{ ref('contas_bombas') }}
    where sem_vazao
    union all
    select leito, 'bomba_sem_peso', nome || ': sem peso, dose por kg não calculada'
    from {{ ref('contas_bombas') }}
    where sem_peso
    union all
    select leito, 'bomba_vazao_ilegivel', nome || ': ' || vazoes_ilegiveis || ' célula(s) de vazão ilegível(is), fora da sequência'
    from {{ ref('contas_bombas') }}
    where vazoes_ilegiveis > 0
    union all
    select
        leito,
        'bomba_com_duas_diluicoes',
        nome || ': ' || diluicoes_prescritas || ' diluições na prescrição (' || diluicao || ')'
        || case
            when concentracao_unica then ', mesma concentração: conferir se é repetição'
            else ': dose não calculada, confirmar qual está correndo'
        end
    from {{ ref('contas_bombas') }}
    where diluicoes_prescritas > 1
    union all
    select
        leito,
        'bomba_sem_diluicao',
        nome || ': corre na folha ' || case when primeira = ultima then 'às ' else 'das ' || primeira || ' às ' end || ultima
        || ' h sem diluição na prescrição: dose não calculada, fora da evolução e da ficha'
    from correndo_sem_diluicao
    union all
    select leito, 'dose_em_bomba_alta', texto
    from {{ ref('regras_alertas_de_dose') }}
    where efeito = 'aviso'
),

-- ClCr: só se avisa de quem tem tudo para a conta (peso, idade, sexo e creatinina atual)
do_clearance as (
    select
        paciente.leito,
        unnest([
            case
                when paciente.em_dialise then struct_pack(
                    codigo := 'clearance_dialise',
                    texto := 'em TRS: ClCr por Cockcroft-Gault não calculado (não serve para ajustar dose; vale a modalidade '
                    || 'de TRS)')
            end,
            case
                when clearance.creatinina_subindo then struct_pack(
                    codigo := 'clearance_cr_subindo',
                    texto := 'ClCr por Cockcroft-Gault com creatinina em ascensão (' || creatinina.anterior || ' => '
                    || creatinina.atual || '): superestima a função renal')
            end,
            case
                when clearance.clearance is not null and paciente.imc >= {{ parametro('imc_que_avisa') }} then struct_pack(
                    codigo := 'clearance_imc',
                    texto := 'IMC ' || cast(round_even(paciente.imc, 0) as integer) || ': o ClCr por Cockcroft-Gault com o peso '
                    || 'real superestima a função renal (considerar o peso ajustado)')
            end
        ]) as aviso
    from {{ ref('contas_paciente') }} as paciente
    inner join {{ ref('contas_clearance_de_creatinina') }} as clearance on clearance.leito = paciente.leito
    inner join {{ ref('contas_exames_da_evolucao') }} as creatinina
        on creatinina.leito = paciente.leito
        and creatinina.analito = 'creatinina'
    where paciente.peso_kg is not null and paciente.idade_anos is not null and paciente.sexo is not null
),

-- dias de UTI e de antibiótico
inicios_prescritos as (
    select leito, list(distinct inicio order by inicio) as inicios
    from {{ ref('contas_dias_do_antibiotico') }}
    where origem = 'prescricao' and inicio is not null
    group by leito
),

inicios_nos_textos as (
    select leito, inicio, string_agg(distinct onde, ' e na ' order by onde) as onde
    from (
        select leito, inicio, case origem when 'evolucao' then 'evolução' else 'ficha' end as onde
        from {{ ref('contas_dias_do_antibiotico') }}
        where origem <> 'prescricao' and not suspenso and inicio is not null
    )
    group by leito, inicio
),

dos_dias as (
    select
        pacientes.leito,
        'uti_implausivel' as codigo,
        'admissão na UTI ' || strftime(pacientes.admitido_na_uti_em, '%d/%m/%Y') || ': dia de UTI fora do plausível' as texto
    from {{ ref('preparado_pacientes') }} as pacientes
    inner join {{ ref('contas_dias') }} as dias on dias.leito = pacientes.leito
    where pacientes.admitido_na_uti_em is not null and dias.dia_de_uti is null
    union all
    select distinct
        leito,
        'antibiotico_inicio_depois',
        'ATB com início ' || case when inicio is null then 'inválido' else 'depois do plantão' end || ': ' || trecho
    from {{ ref('contas_dias_do_antibiotico') }}
    where not suspenso and dia is null
    union all
    select distinct leito, 'antibiotico_ha_muito_tempo', 'ATB há ' || dia || ' dias ' || trecho || ': conferir a data de início'
    from {{ ref('contas_dias_do_antibiotico') }}
    where not suspenso and dia > {{ parametro('dias_de_antibiotico_que_avisa') }}
    union all
    select
        textos.leito,
        'antibiotico_inicio_diverge',
        'ATB com início ' || strftime(textos.inicio, '%d/%m') || ' na ' || textos.onde || ' e '
        || coalesce(array_to_string([strftime(dia, '%d/%m') for dia in prescritos.inicios], ', '), 'nenhum')
        || ' na prescrição: conferir'
    from inicios_nos_textos as textos
    left join inicios_prescritos as prescritos on prescritos.leito = textos.leito
    where not coalesce(list_contains(prescritos.inicios, textos.inicio), false)
),

-- identificação, alergia e prescrição
fontes_da_alergia as (
    select
        situacoes.leito,
        por_fonte.item.situacao as situacao,
        case por_fonte.item.situacao when 'tem' then 1 when 'nega' then 2 else 3 end as lugar,
        replace(replace(replace(replace(
            por_fonte.item.fonte, 'prescricao', 'prescrição'), 'evolucao', 'evolução'), 'admissao', 'admissão'), '_', ' ') as fonte,
        case por_fonte.item.situacao
            when 'tem' then 'diz ' || coalesce(string_agg(alergias.como_escrita, ', ' order by alergias.como_escrita), 'tem')
            when 'nega' then 'diz nega'
            else 'não traz registro'
        end as o_que_diz
    from {{ ref('preparado_situacao_da_alergia') }} as situacoes
    cross join unnest(situacoes.situacao_por_fonte) as por_fonte (item)
    left join {{ ref('preparado_alergias') }} as alergias
        on alergias.leito = situacoes.leito
        and list_contains(alergias.fontes, por_fonte.item.fonte)
    group by situacoes.leito, por_fonte.item
),

da_prescricao as (
    select
        leito,
        'alergia_diverge' as codigo,
        'alergia diverge: ' || string_agg(fonte || ' ' || o_que_diz, ', ' order by lugar, fonte) as texto
    from fontes_da_alergia
    group by leito
    having bool_or(situacao = 'tem') and bool_or(situacao <> 'tem')
    union all
    select situacoes.leito, 'alergia_sem_registro', 'alergia sem registro em nenhuma fonte: a ficha saiu com "?"'
    from {{ ref('preparado_situacao_da_alergia') }} as situacoes
    inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.leito = situacoes.leito
    where situacoes.situacao = 'sem_registro' and list_contains(pacientes.documentos, 'ficha')
    union all
    select distinct
        leito,
        'farmaco_fora_da_tabela',
        farmaco || ': fora da tabela de fármacos, alergia conferida só pelo nome e duplicidade não conferida'
    from {{ ref('preparado_farmacos_prescritos') }}
    where classe is null
    union all
    select
        leito,
        'leito_diverge',
        'leito diverge: ' || {{ juntar([
            "'folha ' || leito_na_folha", "'prescrição ' || leito_na_prescricao", "'evolução ' || leito_na_evolucao_anterior"
        ], ', ') }}
    from {{ ref('preparado_pacientes') }}
    where len(list_distinct([leito_na_folha, leito_na_prescricao, leito_na_evolucao_anterior])) > 1
    union all
    select
        itens.leito,
        'profilaxia_sem_tev_lamg',
        'PROFILAXIA só tem TEV e LAMG; "' || itens.nome || '" vai em outro sistema'
    from {{ ref('preparado_prescricao') }} as itens
    where
        itens.rotulo_impresso = 'profilaxia'
        and itens.tipo <> 'profilaxia_mecanica'
        and not exists (
            select 1
            from {{ ref('farmacos') }} as farmacos
            where list_contains(itens.farmacos, farmacos.farmaco)
                and farmacos.classe in ('anticoagulante', 'ibp', 'antagonista_h2', 'protetor_da_mucosa')
        )
    union all
    select
        leito,
        'sonda_sem_agua',
        'DIETA em TNE sem a água pela sonda na ficha (pôr volume e frequência da prescrição; sem água prescrita, escrever '
        || '"sem água prescrita")'
    from {{ ref('preparado_prescricao') }}
    where situacao = 'em_uso'
    group by leito
    having bool_or(dieta_por_sonda) and not bool_or(tipo = 'agua_pela_sonda')
),

-- exames
exames as (
    select
        pacientes.leito,
        exames.* exclude (chave_paciente),
        analitos.codigo is not null as na_tabela,
        analitos.nome_na_planilha,
        analitos.unidade_na_planilha,
        coalesce(analitos.rotulo_na_evolucao, analitos.nome_na_planilha) as rotulo,
        analitos.unidade_na_evolucao,
        analitos.e_da_gasometria,
        plantao.exames_ate,
        plantao.exames_ate - to_hours(cast({{ parametro('horas_do_exame_atual') }} as integer)) as inicio_do_atual
    from {{ ref('preparado_exames') }} as exames
    inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.chave_paciente = exames.chave_paciente
    cross join plantao
    left join {{ ref('analitos') }} as analitos on analitos.codigo = exames.analito
),

ultimas_coletas as (
    select
        pacientes.leito,
        pacientes.internado_em,
        plantao.exames_ate,
        max(exames.coletado_em) as ultima,
        plantao.exames_ate - to_hours(cast({{ parametro('horas_do_exame_atual') }} as integer)) as inicio_do_atual
    from {{ ref('preparado_pacientes') }} as pacientes
    cross join plantao
    left join exames
        on exames.leito = pacientes.leito
        and exames.coletado_em <= plantao.exames_ate
        and exames.coletado_em >= coalesce(pacientes.internado_em, exames.coletado_em)
    where list_contains(pacientes.documentos, 'evolucao')
    group by pacientes.leito, pacientes.internado_em, plantao.exames_ate
),

dos_exames as (
    select distinct leito, 'gaso_sem_hora' as codigo, 'Gaso de ' || strftime(coletado_em, '%d/%m') || ' sem hora no laudo' as texto
    from exames
    where
        e_da_gasometria
        and not coleta_com_hora
        and coletado_em <= exames_ate
        -- sem a hora, a coleta pode ser de qualquer momento do dia: conta se o fim dele cai no prazo do exame atual
        and coletado_em + interval 1 day > inicio_do_atual
    union all
    select distinct
        leito,
        'exame_fora_da_tabela',
        coalesce(nome_no_laudo, analito) || ': exame fora da tabela, saiu só na planilha em OUTROS'
    from exames
    where not na_tabela
    union all
    select
        leito,
        'exame_em_outra_escala',
        rotulo || ' ' || valor || ' com unidade "' || unidade || '" (o bloco escreve ' || unidade_na_evolucao
        || '): sem valor na evolução e na ficha, ler no laudo'
    from exames
    where
        em_outra_escala
        and coletado_em <= exames_ate
        and date_diff('day', coletado_em, exames_ate) < {{ parametro('dias_da_serie_da_ficha') }}
    union all
    select distinct
        leito,
        'exame_com_unidade_diferente',
        nome_na_planilha || ': unidade do laudo "' || unidade || '", a planilha usa "' || unidade_na_planilha || '"'
    from exames
    where
        not em_outra_escala
        and replace({{ sem_acento('unidade') }}, ' ', '') <> replace({{ sem_acento('unidade_na_planilha') }}, ' ', '')
    union all
    select
        sem_fonte.leito,
        'exame_fora_do_texto_do_laudo',
        coalesce(analitos.nome_na_planilha, sem_fonte.analito) || ' ' || sem_fonte.valor || ' de '
        || strftime(sem_fonte.coletado_em, '%d/%m %H:%M') || ' não aparece no texto do laudo '
        || sem_fonte.identificador_do_laudo || ': conferir'
    from {{ ref('regras_exames_sem_fonte_no_laudo') }} as sem_fonte
    left join {{ ref('analitos') }} as analitos on analitos.codigo = sem_fonte.analito
    union all
    select
        leito,
        case when ultima is null then 'exame_nenhum' else 'exame_sem_coleta_recente' end,
        case
            when ultima is null
                then 'nenhum valor de laboratório' || coalesce(' desde ' || strftime(internado_em, '%d/%m/%Y'), '')
            else 'nenhuma coleta nas ' || cast({{ parametro('horas_do_exame_atual') }} as integer) || ' h antes de '
                || strftime(exames_ate, '%d/%m %H:%M') || ' (última: ' || strftime(ultima, '%d/%m %H:%M')
                || '); seção Laboratório vazia'
        end
    from ultimas_coletas
    where ultima is null or ultima < inicio_do_atual
    union all
    select
        pendentes.leito,
        'pendencia_antiga',
        count(*) || ' pedido(s) colhido(s) há mais de ' || cast({{ parametro('dias_da_pendencia_antiga') }} as integer)
        || ' dias ainda com exame sem resultado no site'
    from {{ ref('preparado_exames_pendentes') }} as pendentes
    cross join plantao
    where pendentes.solicitado_em < plantao.exames_ate - to_days(cast({{ parametro('dias_da_pendencia_antiga') }} as integer))
    group by pendentes.leito
    union all
    select leito, codigo, texto
    from {{ ref('regras_avisos_do_site') }}
),

-- textos escritos pelo leitor
nomes_dos_textos (codigo, nome) as (
    values
    ('exame_fisico', 'exame físico'), ('eventos', 'eventos'), ('impressao', 'impressão'), ('plano', 'plano'),
    ('hipotese', 'hipóteses'), ('dispositivo', 'dispositivos'), ('pendencia', 'pendências'),
    ('exame_de_imagem', 'exames de imagem')
),

textos_lidos as (
    select textos.leito, nomes.nome as onde, textos.texto
    from (
        select leito, secao as codigo, texto from {{ ref('preparado_textos_da_evolucao') }}
        union all
        select leito, quadro as codigo, texto from {{ ref('preparado_quadros_da_ficha') }}
    ) as textos
    inner join nomes_dos_textos as nomes on nomes.codigo = textos.codigo
    union all
    select leito, 'prescrição', nome || coalesce(' ' || complemento, '') from {{ ref('preparado_prescricao') }}
    union all
    select leito, 'alergia', como_escrita from {{ ref('preparado_alergias') }}
    union all
    select leito, 'dieta', dieta from {{ ref('preparado_pacientes') }}
    union all
    select leito, 'suporte de O2', suporte_de_o2 from {{ ref('preparado_pacientes') }}
    union all
    select leito, 'evacuação', evacuacao from {{ ref('preparado_pacientes') }}
),

secoes as (
    select
        pacientes.leito,
        count(*) filter (where textos.secao = 'impressao') as problemas,
        count(*) filter (where textos.secao = 'plano') as ordens_do_plano,
        count(distinct textos.numero_do_tema) filter (where textos.secao = 'plano') as temas_do_plano,
        coalesce(bool_or(
            contains(lower(coalesce(textos.tema, '') || ' ' || textos.texto), 'profilax')
        ) filter (where textos.secao = 'plano'), false) as tem_profilaxias
    from {{ ref('preparado_pacientes') }} as pacientes
    left join {{ ref('preparado_textos_da_evolucao') }} as textos on textos.leito = pacientes.leito
    group by pacientes.leito
),

dos_textos as (
    select distinct textos.leito, 'duvida_no_texto' as codigo, '"?" em ' || textos.onde || ': ' || textos.texto[1:70] as texto
    from textos_lidos as textos
    inner join {{ ref('textos_proibidos') }} as duvida
        on duvida.efeito = 'aviso'
        and regexp_matches(textos.texto, duvida.padrao)
    union all
    select
        leito,
        'impressao_com_seta',
        'seta ou "=" na Impressão (escrever a tendência em palavras): ' || texto[1:70]
    from {{ ref('preparado_textos_da_evolucao') }}
    where secao = 'impressao' and regexp_matches(texto, '[↑↓→]|(^|[^<>=!])=([^=>]|$)')
    union all
    select leito, 'plano_sem_profilaxias', 'plano sem a linha de Profilaxias (TEV, LAMG, cabeceira)'
    from secoes
    where ordens_do_plano > 0 and not tem_profilaxias
    union all
    select
        leito,
        'plano_com_menos_temas',
        problemas || ' problema(s) na Impressão e só ' || temas_do_plano || ' item(ns) no plano'
    from secoes
    where ordens_do_plano > 0 and temas_do_plano < problemas
    union all
    select pacientes.leito, 'pendencias_fora_de_3_a_7', count(quadros.leito) || ' pendência(s) na ficha (o combinado é de 3 a 7)'
    from {{ ref('preparado_pacientes') }} as pacientes
    left join {{ ref('preparado_quadros_da_ficha') }} as quadros
        on quadros.leito = pacientes.leito
        and quadros.quadro = 'pendencia'
    where list_contains(pacientes.documentos, 'ficha')
    group by pacientes.leito
    having count(quadros.leito) not between 3 and 7
    union all
    select leito, 'alertas_demais', count(*) || ' alertas do leitor (até 3, frases curtas)'
    from {{ ref('preparado_alertas_do_plantao') }}
    group by leito
    having count(*) > {{ parametro('maximo_de_alertas_do_leitor') }}
),

-- arquivos da entrada
tipos_esperados (tipo, nome) as (
    values
    ('controles', 'controles'), ('prescricao', 'prescrição'), ('evolucao_anterior', 'evolução anterior'), ('laudo', 'laudo')
),

pares_de_folhas as (
    select
        (select sum(paginas) // 2 from {{ ref('preparado_arquivos_de_entrada') }} where tipo = 'controles') as pares,
        (
            select count(*) from {{ ref('preparado_pacientes') }} where list_contains(documentos, 'evolucao')
        ) as leitos_com_evolucao
),

da_entrada as (
    select
        'entrada_paginas_impares' as codigo,
        arquivo || ': ' || paginas || ' páginas (ímpar): o par sinais vitais + balanço de algum leito está incompleto ou há '
        || 'página repetida' as texto
    from {{ ref('preparado_arquivos_de_entrada') }}
    where tipo = 'controles' and paginas % 2 = 1
    union all
    select 'entrada_sem_tipo', arquivo || ': está em inputs/ e não foi classificado em arquivos_da_entrada.json'
    from {{ ref('preparado_arquivos_de_entrada') }}
    where tipo is null
    union all
    select 'entrada_faltando', 'nenhum arquivo de ' || esperados.nome || ' na entrada'
    from tipos_esperados as esperados
    where esperados.tipo not in (select tipo from {{ ref('preparado_arquivos_de_entrada') }} where tipo is not null)
    union all
    select
        'entrada_pares_diferentes',
        pares || ' par(es) de folhas de controle para ' || leitos_com_evolucao || ' leito(s) com evolução'
    from pares_de_folhas
    where leitos_com_evolucao > 0 and pares <> leitos_com_evolucao
),

avisos as (
    select leito, codigo, texto from dos_vitais
    union
    select leito, codigo, texto from do_balanco
    union
    select leito, codigo, texto from do_peso
    union
    select leito, codigo, texto from das_bombas
    union
    select leito, aviso.codigo, aviso.texto from do_clearance where aviso is not null
    union
    select leito, codigo, texto from dos_dias
    union
    select leito, codigo, texto from da_prescricao
    union
    select leito, codigo, texto from dos_exames
    union
    select leito, codigo, texto from dos_textos
    union
    select null as leito, codigo, texto from da_entrada
)

select
    avisos.leito,
    avisos.codigo,
    avisos.texto,
    codigos.depende_do_medico,
    codigos.e_alerta,
    codigos.prioridade
from avisos
left join codigos on codigos.codigo = avisos.codigo
