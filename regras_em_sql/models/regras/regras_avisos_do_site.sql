-- Leito × aviso da busca no Banco de Resultados. Sem busca feita para o plantão, nenhum.
with pesquisados as (
    select leito, cast(internado_em as date) as internado_em
    from {{ linhas_do_site('pacientes_pesquisados', ['chave_plantao', 'leito', 'internado_em', 'pesquisado_em']) }}
    where chave_plantao = '{{ var("chave_plantao") }}'
    qualify row_number() over (partition by leito order by pesquisado_em desc) = 1
),

achados as (
    select
        pesquisados.leito,
        pesquisados.internado_em,
        count(*) filter (where laudos.e_do_paciente) as do_paciente,
        count(*) filter (where laudos.nome_parecido) as parecidos
    from pesquisados
    left join {{ ref('preparado_laudos_do_site') }} as laudos on laudos.leito = pesquisados.leito
    group by pesquisados.leito, pesquisados.internado_em
),

respostas as (
    select id_doc, resposta_do_site
    from {{ linhas_do_site('pdfs_dos_laudos', ['id_doc', 'resposta_do_site']) }}
    qualify row_number() over (partition by id_doc order by cast(_dlt_load_id as double) desc) = 1
)

select
    leito,
    'site_sem_laudo' as codigo,
    'nenhum laudo com o nome exato desde ' || strftime(internado_em, '%d/%m/%Y')
    || case when parecidos > 0 then ': ' || parecidos || ' laudo(s) com nome parecido, conferir a grafia' else '' end as texto
from achados
where do_paciente = 0
union all
select
    laudos.leito,
    'site_sem_pdf' as codigo,
    'laudo colhido em ' || strftime(laudos.coletado_em, '%d/%m %H:%M') || ': o site não devolveu o PDF' as texto
from {{ ref('preparado_laudos_do_site') }} as laudos
inner join respostas on respostas.id_doc = laudos.id_doc
where
    laudos.e_do_paciente
    -- "JVBERi0" é o começo de todo PDF em base64; a resposta vem às vezes entre aspas
    and not starts_with(ltrim(coalesce(respostas.resposta_do_site, ''), '" '), 'JVBERi0')
