-- As abas da planilha de exames, na ordem: o Resumo e uma por paciente do plantão ("L02 " e o primeiro nome), com o título,
-- a nota e o painel de cada uma. O Excel recusa certos sinais e mais de 31 letras no nome da aba.
with pacientes as (
    select
        pacientes.leito,
        upper(trim(pacientes.nome)) as nome,
        string_split(trim(regexp_replace(pacientes.nome, '[\[\]:*?/\\]+', ' ', 'g'), ' '''), ' ')[1] as primeiro_nome,
        dias.internado_desde,
        count(distinct exames.coletado_em) as coletas
    from {{ ref('preparado_pacientes') }} as pacientes
    inner join {{ ref('contas_dias') }} as dias on dias.leito = pacientes.leito
    left join {{ ref('preparado_exames') }} as exames on exames.chave_paciente = pacientes.chave_paciente
    group by all
),

paineis as (
    select elemento, celula_do_painel from {{ ref('formato_da_planilha') }}
)

select
    0 as ordem,
    'Resumo' as aba,
    cast(null as varchar) as leito,
    'EXAMES DA INTERNAÇÃO · UTI ' || plantao.unidade || ' · plantão ' || plantao.turno || ' '
        || strftime(plantao.data, '%d/%m/%Y') as titulo,
    coalesce('Banco de Resultados, consulta de '
        || {{ dia_e_hora('plantao.consulta_de_exames_em', 'plantao.consulta_com_hora', '%d/%m/%Y') }} || '. ', '')
        || 'Data e hora = coleta.' as nota,
    paineis.celula_do_painel
from {{ ref('preparado_plantao') }} as plantao
inner join paineis on paineis.elemento = 'painel_do_resumo'
union all
select
    row_number() over (order by pacientes.leito),
    left('L' || pacientes.leito || ' ' || upper(pacientes.primeiro_nome[1]) || lower(pacientes.primeiro_nome[2:]), 31),
    pacientes.leito,
    'LEITO ' || pacientes.leito || '  ·  ' || pacientes.nome,
    'DIH: ' || coalesce(strftime(pacientes.internado_desde, '%d/%m/%Y'), '?')
        || '  ·  ' || pacientes.coletas || case when pacientes.coletas = 1 then ' coleta' else ' coletas' end
        || '  ·  gaso: pO2 > ' || cast({{ parametro('po2_que_separa_arterial') }} as integer)
        || ' = arterial (A), ≤ ' || cast({{ parametro('po2_que_separa_arterial') }} as integer) || ' = venosa (V)',
    paineis.celula_do_painel
from pacientes
inner join paineis on paineis.elemento = 'painel_do_paciente'
