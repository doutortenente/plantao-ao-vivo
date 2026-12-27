-- As tentativas para a ficha caber em 1 folha, da mais arejada para a mais apertada (seed `variantes_do_ajuste`), do jeito
-- que o preenchimento usa: o fim do nome do estilo do Word, os tamanhos em meios pontos e a folga da medição.
select
    ordem,
    grupo,
    case when denso then 'Denso' else '' end as sufixo_do_estilo,
    struct_pack(corpo := corpo_em_meios_pontos, rotulo := rotulo_em_meios_pontos) as tamanhos,
    se_necessario_na_direita,
    linhas_de_anotacao,
    linhas_de_intercorrencia,
    -- somada à margem de baixo só para medir: o Word imprime mais alto que o LibreOffice (FOLGA_MEDICAO do
    -- código antigo: git show 5961578:gerador/estilo.py)
    1.5 as folga_da_medicao_em_cm
from {{ ref('variantes_do_ajuste') }}
