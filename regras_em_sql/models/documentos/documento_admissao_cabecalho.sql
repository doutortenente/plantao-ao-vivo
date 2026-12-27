-- O topo da nota de admissão de cada leito e o nome do arquivo dela, que é um por leito. "1º dia" porque a nota é do dia
-- da admissão, que é o D1.
select
    row_number() over (order by pacientes.leito) as ordem,
    pacientes.leito,
    arquivos.nome as arquivo,
    pacientes.leito || ' - ' || upper(pacientes.nome) as linha_1,
    'ADMISSÃO UTI ' || plantao.unidade || ' - ' || strftime(plantao.data, '%d/%m/%y') || ' ' || upper(plantao.turno)
        as linha_2,
    {{ juntar([
        "'Paciente' || coalesce(' de ' || pacientes.idade_anos || ' anos', '')",
        'admissoes.descritor',
        "'em 1º dia de ' || case when admissoes.reinternacao then 'reinternação' else 'internação' end
            || ' em UTI por quadro de:'",
    ], ', ') }} as abertura
from {{ ref('preparado_pacientes') }} as pacientes
cross join {{ ref('preparado_plantao') }} as plantao
inner join {{ ref('documento_nomes_dos_arquivos') }} as arquivos
    on arquivos.documento = 'admissao' and arquivos.leito = pacientes.leito
left join {{ ref('preparado_admissoes') }} as admissoes on admissoes.leito = pacientes.leito
