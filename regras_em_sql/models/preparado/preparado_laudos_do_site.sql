-- Leito × laudo do Banco de Resultados, só os do nome exato do paciente e os de nome parecido (que nunca são dele sem o
-- médico conferir a grafia). A pesquisa por nome traz homônimo e laudo de outra internação: vale como do paciente o de
-- nome exato colhido a partir da data de internação.
with pesquisados as (
    select leito, {{ nome_comparado('nome') }} as nome, cast(internado_em as date) as internado_em
    from {{ linhas_do_site('pacientes_pesquisados', ['chave_plantao', 'leito', 'nome', 'internado_em', 'pesquisado_em']) }}
    where chave_plantao = '{{ var("chave_plantao") }}'
    qualify row_number() over (partition by leito order by pesquisado_em desc) = 1
),

laudos as (
    select
        id_doc,
        {{ nome_comparado("regexp_replace(nm_doc_titulo, '^.*?\\d{6,}\\s*-\\s*', '')") }} as nome_no_laudo,
        {{ data_do_site('dt_doc_real') }} as coletado_em,
        {{ data_do_site('dt_doc_incl') }} as incluido_em,
        try_cast(ds_doc_exames as json) as lista_de_exames
    from {{ linhas_do_site('laudos', ['id_doc', 'nm_doc_titulo', 'dt_doc_real', 'dt_doc_incl', 'ds_doc_exames']) }}
    qualify row_number() over (partition by id_doc order by cast(_dlt_load_id as double) desc) = 1
),

-- o site às vezes manda o JSON dentro de um texto, e um exame só vem como objeto, não como lista
exames_do_laudo as (
    select
        * exclude (lista_de_exames),
        json_extract(
            case when json_type(lista_de_exames) = 'VARCHAR' then try_cast(lista_de_exames ->> '$' as json) else lista_de_exames end,
            '$.SL_EXAMES.EXAME') as exame
    from laudos
),

com_exames as (
    select
        * exclude (exame),
        [
            struct_pack(
                nome := coalesce(trim(item ->> '$.NOME'), ''),
                pendente := upper(trim(coalesce(item ->> '$.PENDENTE', 'N'))) <> 'N')
            for item in case json_type(exame) when 'ARRAY' then cast(exame as json[]) when 'OBJECT' then [exame] else [] end
        ] as itens
    from exames_do_laudo
),

comparados as (
    select
        pesquisados.leito,
        pesquisados.internado_em,
        com_exames.*,
        pesquisados.nome = com_exames.nome_no_laudo as nome_exato,
        list_has_all(string_split(pesquisados.nome, ' '), string_split(com_exames.nome_no_laudo, ' '))
        or list_has_all(string_split(com_exames.nome_no_laudo, ' '), string_split(pesquisados.nome, ' ')) as palavras_em_comum,
        bool_or(pesquisados.nome = com_exames.nome_no_laudo) over (partition by com_exames.id_doc) as e_de_algum_paciente
    from pesquisados
    cross join com_exames
)

select
    leito,
    id_doc,
    nome_no_laudo,
    nome_exato,
    palavras_em_comum and not e_de_algum_paciente as nome_parecido,
    coletado_em,
    incluido_em,
    coalesce(coletado_em >= internado_em, false) as depois_da_internacao,
    [item.nome for item in itens] as exames,
    [item.nome for item in itens if item.pendente] as pendentes,
    coalesce(list_bool_or([item.pendente for item in itens]), false) as pendente,
    nome_exato and coalesce(coletado_em >= internado_em, false) as e_do_paciente
from comparados
where nome_exato or (palavras_em_comum and not e_de_algum_paciente)
