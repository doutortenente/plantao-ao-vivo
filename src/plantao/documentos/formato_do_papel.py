"""Formato do papel da evolução, da ficha-cola e da admissão que o código usa ou confere.

O resto (margens, entrelinhas, fios, larguras das colunas) está desenhado nos modelos de modelos/; as margens da
evolução e da admissão, que são regra dele, são conferidas nos testes.
"""

FONTE = "Times New Roman"

# Tamanhos, em pontos. O rótulo da ficha é sempre um ponto abaixo do corpo em uso.
TAMANHO_DO_CORPO = 10
CORPOS_DA_FICHA = (10, 9.5, 9)  # o corpo da ficha desce nesta ordem quando a folha não cabe
TAMANHO_DO_NOME = 13
TAMANHO_DO_NUMERO_DO_LEITO = 20
TAMANHO_DO_ROTULO_LEITO = 8
TAMANHO_DA_LINHA_DE_ANOTACAO = 6  # trecho invisível que dá a altura da linha pautada
TAMANHO_DO_ESPACADOR = 2  # parágrafo que só carrega um fio

TAMANHOS_APROVADOS_NA_EVOLUCAO = frozenset({TAMANHO_DO_CORPO})
TAMANHOS_APROVADOS_NA_FICHA = frozenset(
    {
        *CORPOS_DA_FICHA,
        *(corpo - 1 for corpo in CORPOS_DA_FICHA),
        TAMANHO_DO_NOME,
        TAMANHO_DO_NUMERO_DO_LEITO,
        TAMANHO_DO_ROTULO_LEITO,
        TAMANHO_DA_LINHA_DE_ANOTACAO,
        TAMANHO_DO_ESPACADOR,
    }
)

PRETO = "000000"  # o texto é sempre preto; o cinza só aparece em fio e em fundo

# Pé da ficha-cola, em centímetros.
MARGEM_DE_BAIXO_DA_FICHA_CM = 0.7
FOLGA_DE_MEDICAO_CM = 1.5  # somada à margem de baixo só ao medir: o Word desenha mais alto que o LibreOffice
