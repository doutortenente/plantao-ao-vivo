-- Leito × ordem: um item da prescrição por linha. `rotulo_impresso` é o quadro em que ele sai: SN, ACM e suspenso pela
-- situação, menos o "se necessário" da pele, que fica em PELE; protetor gástrico (IBP e anti-H2) sempre em PROFILAXIA;
-- o resto, no rótulo que o leitor deu. fora_da_ficha: aferição de glicemia, escala de correção e cuidado de enfermagem, que
-- nenhuma ficha entregue traz (docs/reescrita-plano.md, decisão 53).
with itens as (
    select
        * exclude (farmacos),
        [{{ sem_acento('item') }} for item in coalesce(cast(farmacos as varchar[]), [])] as farmacos
    from {{ linhas_da_ultima_carga('prescricao') }}
),

protetores as (
    select list(farmaco) as farmacos
    from {{ ref('farmacos') }}
    where classe in ('ibp', 'antagonista_h2')
)

select
    itens.leito,
    itens.ordem,
    itens.rotulo,
    case
        when itens.situacao = 'se_necessario' and itens.rotulo <> 'pele' then 'sn'
        when itens.situacao = 'acm' then 'acm'
        when itens.situacao = 'suspenso' then 'suspenso'
        when list_has_any(itens.farmacos, protetores.farmacos) then 'profilaxia'
        else itens.rotulo
    end as rotulo_impresso,
    itens.nome,
    itens.complemento,
    itens.farmacos,
    itens.situacao,
    itens.tipo,
    itens.tipo in ('afericao_de_glicemia', 'correcao_de_glicemia', 'cuidado') as fora_da_ficha,
    itens.dieta_por_sonda,
    itens.inicio_do_antibiotico,
    itens.dia_final_do_antibiotico,
    itens.fonte,
    itens.pagina
from itens
cross join protetores
