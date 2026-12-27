-- Leito × diluição prescrita. Ampola de outra apresentação vem preenchida; senão vale a da seed. Os campos lidos são para
-- erro_bomba_fora_da_faixa: ampola com "?" não pode virar o valor da seed.
select
    leito,
    {{ sem_acento('droga') }} as droga,
    nome_na_prescricao,
    {{ numero_lido('ampolas') }} as ampolas,
    {{ numero_lido('miligramas_por_ampola') }} as miligramas_por_ampola,
    {{ numero_lido('mililitros_por_ampola') }} as mililitros_por_ampola,
    {{ numero_lido('diluente_ml') }} as diluente_ml,
    {{ numero_lido('volume_final_ml') }} as volume_final_ml,
    ampolas as ampolas_lidas,
    miligramas_por_ampola as miligramas_por_ampola_lidos,
    mililitros_por_ampola as mililitros_por_ampola_lidos,
    coalesce(diluente_ml, volume_final_ml) as volume_lido,
    fonte,
    pagina
from {{ linhas_da_ultima_carga('bombas_de_infusao') }}
