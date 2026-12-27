-- Dois valores para o mesmo exame da mesma coleta, nesta leitura: o banco teria de escolher um. Sai do bruto, porque
-- preparado_exames já traz um só. O mesmo valor duas vezes não reprova. Entre plantões, a escolha é a de preparado_exames.
select
    leito,
    coletado_em,
    analito,
    'L' || leito || ': exames_de_laboratorio.json traz mais de um valor de ' || analito || ' na coleta de '
        || {{ dia_e_hora('cast(coletado_em as timestamp)', 'length(coletado_em) > 10') }} || ' ('
        || string_agg(distinct trim(valor), ' e ' order by trim(valor))
        || '). Duas amostras na mesma hora: `amostra` 2 na segunda. Laudo retificado: fica só o liberado por último' as mensagem
from {{ linhas_da_ultima_carga('exames_de_laboratorio') }}
where not amostra_da_maquina_de_dialise
group by leito, coletado_em, analito, amostra
having count(distinct {{ valor_comparado('valor') }}) > 1
