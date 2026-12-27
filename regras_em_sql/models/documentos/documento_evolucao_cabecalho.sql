-- As duas linhas do topo de cada leito da evolução. A parte sem fonte sai fora da segunda linha.
select
    row_number() over (order by pacientes.leito) as ordem,
    pacientes.leito,
    'LEITO ' || pacientes.leito || '  ' || upper(pacientes.nome) as titulo,
    {{ juntar([
        "nullif(concat(pacientes.idade_anos, pacientes.sexo), '')",
        "'D' || dias.dia_de_uti || ' UTI'",
        "'Evolução ' || case plantao.turno when 'noturno' then 'noturna' when 'diurno' then 'diurna' end
            || ' UTI ' || plantao.unidade",
        "strftime(plantao.data, '%d/%m/%Y')",
    ], '  ·  ') }} as subtitulo
from {{ ref('preparado_pacientes') }} as pacientes
cross join {{ ref('preparado_plantao') }} as plantao
left join {{ ref('contas_dias') }} as dias on dias.leito = pacientes.leito
where list_contains(pacientes.documentos, 'evolucao')
