-- Totais escritos no rodapé da folha, um por leito: só conferem a soma das células.
select
    leito,
    {{ numero_lido('ganhos_ml') }} as ganhos_ml,
    {{ numero_lido('perdas_ml') }} as perdas_ml,
    {{ numero_lido('diurese_ml') }} as diurese_ml,
    {{ numero_lido('bh_ml') }} as bh_ml,
    ganhos_ml as ganhos_lido,
    perdas_ml as perdas_lido,
    diurese_ml as diurese_lido,
    bh_ml as bh_lido,
    fonte,
    pagina
from {{ linhas_da_ultima_carga('rodape_do_balanco') }}
