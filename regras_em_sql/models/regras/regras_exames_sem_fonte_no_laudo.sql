-- Exame transcrito cujo valor não aparece no texto do laudo de onde foi lido. Laudo escaneado, sem camada de texto, não
-- entra: o texto vazio não prova nada.
with laudos as (
    select chave_plantao, identificador_do_laudo, string_agg(texto, ' ' order by pagina) as texto
    from {{ linhas_da_ultima_carga('textos_dos_laudos', todos_os_plantoes=true) }}
    group by chave_plantao, identificador_do_laudo
),

com_numeros as (
    select
        *,
        -- "7.297" no laudo pode ser 7,297 ou 7.297 mil: os dois contam, para não acusar o que está certo
        list_concat({{ numeros_do_texto('texto') }}, {{ numeros_do_texto("replace(texto, '.', ',')") }}) as numeros
    from laudos
    where trim(texto) <> ''
)

select
    pacientes.leito,
    exames.analito,
    exames.valor,
    exames.coletado_em,
    exames.identificador_do_laudo
from {{ ref('preparado_exames') }} as exames
inner join {{ ref('preparado_pacientes') }} as pacientes on pacientes.chave_paciente = exames.chave_paciente
inner join com_numeros as laudos
    on laudos.chave_plantao = exames.plantao_da_leitura
    and laudos.identificador_do_laudo = exames.identificador_do_laudo
where
    case
        when regexp_matches(exames.valor, '\d') then not list_has_all(laudos.numeros, {{ numeros_do_texto('exames.valor') }})
        else not contains({{ sem_acento('laudos.texto') }}, {{ sem_acento('exames.valor') }})
    end
