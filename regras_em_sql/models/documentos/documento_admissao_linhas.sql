-- Leito × bloco × ordem: cada linha da nota de admissão como o Word imprime. `partes` traz o que vai em negrito; `texto` é
-- a mesma linha corrida. Todo bloco sai, com ou sem dado, para o médico completar à mão: o campo vazio fica só com o
-- rótulo (menos os de `sai_vazio` falso na seed) e o bloco sem linha nenhuma, só com o título.
with admissoes as (
    select
        pacientes.leito,
        plantao.data as data_do_plantao,
        coalesce(pacientes.admitido_na_uti_em, plantao.data) as admitido_em,
        lidas.* exclude (leito, descritor, reinternacao, fonte, pagina)
    from {{ ref('preparado_pacientes') }} as pacientes
    cross join {{ ref('preparado_plantao') }} as plantao
    left join {{ ref('preparado_admissoes') }} as lidas on lidas.leito = pacientes.leito
    where list_contains(pacientes.documentos, 'admissao')
),

-- o título dos problemas é a abertura, em documento_admissao_cabecalho; cada campo de texto corrido é um bloco sem título
blocos as (
    select bloco, titulo, row_number() over (order by secao, ordem) as ordem
    from (
        select 1 as secao, 1 as ordem, 'problemas' as bloco, null as titulo
        union all
        select 2, ordem, campo, null from {{ ref('campos_da_admissao') }} where secao = 'texto_corrido'
        union all
        values
            (3, 1, 'dispositivos', 'Dispositivos:'),
            (4, 1, 'uso', 'Uso:'),
            (5, 1, 'sinais_vitais', 'Sinais Vitais admissão:'),
            (6, 1, 'exame_fisico', 'Exame Físico Geral:'),
            (7, 1, 'exames', 'Exames Complementares:'),
            (8, 1, 'plano', 'Plano terapêutico e Condutas:')
    )
),

valores as (
    unpivot (
        select
            * exclude (admitido_em, pas, pad, pam, suporte_de_o2)
            replace (
                fc || ' bpm' as fc,
                fr || ' ipm' as fr,
                dx || ' mg/dl' as dx,
                temperatura || ' °C' as temperatura,
                {{ juntar(["spo2 || '%'", 'suporte_de_o2'], ', ') }} as spo2
            ),
            pas || ' x ' || pad || coalesce(' (' || pam || ')', '') || ' mmHg' as pa
        from admissoes
    )
    on columns(* exclude (leito, data_do_plantao))
    into name campo value lido
),

valores_limpos as (
    select
        leito,
        campo,
        nullif(regexp_replace(trim({{ dias_do_antibiotico('lido', 'data_do_plantao') }}), '\s+', ' ', 'g'), '') as valor
    from valores
),

textos as (
    select
        lidos.leito,
        lidos.parte,
        lidos.numero_do_tema,
        lidos.ordem,
        lidos.na_linha_do_tema,
        rtrim(trim(lidos.tema), ' .;:') as tema,
        regexp_replace(trim({{ dias_do_antibiotico('lidos.texto', 'admissoes.data_do_plantao') }}), '\s+', ' ', 'g') as texto
    from {{ ref('preparado_textos_da_admissao') }} as lidos
    inner join admissoes on admissoes.leito = lidos.leito
),

-- frase escrita em `texto`, sem tema, é o mesmo que tema sem texto
plano as (
    select
        leito,
        numero_do_tema,
        ordem,
        coalesce(tema, rtrim(texto, ' .;:')) as titulo,
        case when tema is not null then rtrim(texto, ' .;') end as conduta,
        na_linha_do_tema,
        min(ordem) over (partition by leito, numero_do_tema, titulo) as comeco
    from textos
    where parte = 'plano'
),

linhas as (
    select
        admissoes.leito,
        case when campos.secao = 'texto_corrido' then campos.campo else campos.secao end as bloco,
        campos.ordem as item,
        0 as nivel,
        0 as posicao,
        [
            {{ parte("coalesce(campos.prefixo, '') || replace(campos.rotulo, '{data}', strftime(admissoes.admitido_em, '%d/%m/%y'))",
                "campos.secao in ('texto_corrido', 'sinais_vitais')") }},
            {{ parte("' ' || valores_limpos.valor") }}
        ] as partes
    from admissoes
    cross join {{ ref('campos_da_admissao') }} as campos
    left join valores_limpos on valores_limpos.leito = admissoes.leito and valores_limpos.campo = campos.campo
    where campos.sai_vazio or valores_limpos.valor is not null
    union all
    select
        leito,
        case when parte in ('problema', 'subproblema') then 'problemas' else 'exames' end,
        coalesce(numero_do_tema, ordem),
        case when starts_with(parte, 'sub') then 1 else 0 end,
        ordem,
        case parte
            when 'problema' then [{{ parte("coalesce(numero_do_tema || '. ', '') || texto") }}]
            when 'exame' then [
                {{ parte("'- ' || coalesce(tema || ':', '')", 'true') }},
                {{ parte("case when tema is null then texto else ' ' || texto end") }}
            ]
            else [{{ parte("'   => ' || " ~ juntar(['tema', 'texto'], ': ')) }}]
        end
    from textos
    where parte <> 'plano'
    union all
    -- "1. Tema:", com o que é da linha dele; tema sem conduta nenhuma é a frase inteira, em negrito
    select
        leito, 'plano', numero_do_tema, comeco, 0,
        [
            {{ parte("coalesce(numero_do_tema || '. ', '') || titulo || case when count(conduta) = 0 then '.' else ':' end",
                'true') }},
            {{ parte("' ' || string_agg(conduta, '; ' order by ordem) filter (where na_linha_do_tema) || '.'") }}
        ]
    from plano
    group by leito, numero_do_tema, comeco, titulo
    union all
    select
        leito, 'plano', numero_do_tema, comeco, ordem,
        [{{ parte("'- ' || " ~ fechar_frase('conduta', "case when ordem = max(ordem) over do_tema then '.' else ';' end")) }}]
    from plano
    where conduta is not null and not na_linha_do_tema
    window do_tema as (partition by leito, numero_do_tema, titulo)
)

select
    admissoes.leito,
    blocos.ordem as ordem_do_bloco,
    blocos.bloco,
    blocos.titulo as titulo_do_bloco,
    row_number() over (
        partition by admissoes.leito, blocos.ordem order by linhas.item, linhas.nivel, linhas.posicao
    ) as ordem,
    case
        when linhas.leito is null then 'em_branco'
        when blocos.bloco = 'plano' then 'do_plano'
        else 'normal'
    end as tipo,
    [parte for parte in coalesce(linhas.partes, []) if parte.texto <> ''] as partes,
    nullif(array_to_string([parte.texto for parte in linhas.partes], ''), '') as texto
from admissoes
cross join blocos
left join linhas on linhas.leito = admissoes.leito and linhas.bloco = blocos.bloco
