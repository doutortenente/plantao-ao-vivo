-- Data errada (a UTC do OneDrive, o dia trocado) cortaria o balanço inteiro ou não cortaria nada.
select
    pacientes.leito,
    'L' || pacientes.leito || ': folha_escaneada_em (' || strftime(pacientes.folha_escaneada_em, '%d/%m/%Y %H:%M')
    || ') tem de ficar entre as 07 h de ' || strftime(plantao.data_da_folha, '%d/%m/%Y') || ', quando a folha começa, e o fim de '
    || strftime(plantao.data + 1, '%d/%m/%Y') as mensagem
from {{ ref('preparado_pacientes') }} as pacientes
cross join {{ ref('preparado_plantao') }} as plantao
where
    pacientes.folha_escaneada_em < plantao.data_da_folha + interval 7 hours
    or pacientes.folha_escaneada_em >= plantao.data + interval 2 days
