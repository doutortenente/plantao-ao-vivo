"""Formato do papel da evolução, da ficha-cola e da admissão: fonte, tamanhos, cinzas, fios e medidas aprovados."""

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

# Entrelinha, em múltiplo do Word.
ENTRELINHA_DA_EVOLUCAO = 1.08
ENTRELINHA_DA_FICHA = 1.05
ENTRELINHA_DA_ADMISSAO = 1.0

# Cores: o texto é sempre preto; o cinza só aparece em fio e em fundo.
PRETO = "000000"
BRANCO = "FFFFFF"  # borda invisível que alinha as linhas brancas da grade às cinza
CINZA_DO_FIO_GUIA = "A6A6A6"
CINZA_DA_LINHA_DE_ANOTACAO = "8C8C8C"
CINZA_DO_FIO_DE_SECAO = "808080"
CINZA_DA_FAIXA_DE_TITULO = "D0D0D0"
CINZA_DA_FAIXA_DE_SUBTITULO = "E0E0E0"
CINZA_DA_LINHA_ALTERNADA = "EFEFEF"

# Espessura dos fios, em oitavos de ponto (w:sz).
FIO_GUIA = 2
FIO_DE_SECAO = 4
FIO_DE_TITULO = 8
FIO_DA_CAIXA = 12

# Página, em centímetros.
A4_LADO_CURTO_CM = 21.0
A4_LADO_LONGO_CM = 29.7
MARGEM_LATERAL_DA_EVOLUCAO_CM = 2.0
MARGEM_VERTICAL_DA_EVOLUCAO_CM = 1.8
MARGEM_LATERAL_DA_FICHA_CM = 1.0
MARGEM_DE_CIMA_DA_FICHA_CM = 0.8
MARGEM_DE_BAIXO_DA_FICHA_CM = 0.7
DISTANCIA_DO_CABECALHO_CM = 0.3
FOLGA_DE_MEDICAO_CM = 1.5  # somada à margem de baixo só ao medir: o Word desenha mais alto que o LibreOffice
MARGEM_ESQUERDA_DA_ADMISSAO_CM = 1.25
MARGEM_DIREITA_DA_ADMISSAO_CM = 1.34
MARGEM_VERTICAL_DA_ADMISSAO_CM = 2.5

# Grade da ficha-cola, em centímetros.
LARGURA_UTIL_DA_FICHA_CM = 27.7
COLUNA_DOS_CONTROLES_CM = 8.3
COLUNA_DA_PRESCRICAO_CM = 11.0
CAIXA_DO_LEITO_CM = 2.0
DIREITA_DO_CABECALHO_CM = 4.4
FAIXA_DO_EXAME_FISICO_CM = COLUNA_DOS_CONTROLES_CM + COLUNA_DA_PRESCRICAO_CM  # sob as colunas 1 e 2
QUADRO_DO_EXAME_FISICO_CM = 6.2
VAO_ENTRE_OS_QUADROS_CM = 0.2
ROTULO_DA_PRESCRICAO_CM = 2.35
