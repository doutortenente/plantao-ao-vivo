# -*- coding: utf-8 -*-
"""Tokens do papel (evolução, ficha-cola, admissão) — um lugar só para os dois geradores.

Os nomes seguem o design system "Plantão ao Vivo" (família Papel): papel-cinza -> PAPEL_CINZA, etc.
Mudou aqui, muda na evolução e na ficha-cola juntas. Valores aprovados em 11-12/10/2026 (docs/formato-entrega.md);
as exceções de tamanho (8, 9, 13, 20 pt) foram aprovadas como exceção ao "TNR 10 em tudo" em 19/10/2026.
"""

FONTE = "Times New Roman"

# ── tamanhos (pt) ───────────────────────────────────────────────────────────
CORPO = 10            # papel-corpo
AJUSTE = (10, 9.5, 9)  # papel-ajuste-1/2: o corpo da ficha desce nesta ordem quando a folha não cabe
NOME = 13             # papel-nome (ficha)
LEITO = 20            # papel-leito (número na caixa)
LEITO_ROTULO = 8      # papel-leito-rotulo ("LEITO")
PAUTA = 6             # run invisível de cada linha de anotação
ESPACADOR = 2         # parágrafo que só carrega um fio
# rótulos de 9 pt (papel-sub) são sempre CORPO_ATUAL - 1, por isso não têm constante

# ── entrelinha (múltiplo do Word) ────────────────────────────────────────────
ENTRELINHA_EVOLUCAO = 1.08
ENTRELINHA_FICHA = 1.05
ENTRELINHA_ADMISSAO = 1.0

# ── cores (só fios e fundos; texto é sempre preto) ───────────────────────────
PAPEL_TINTA = "000000"
PAPEL_FOLHA = "FFFFFF"            # a folha: borda invisível que alinha as linhas brancas da zebra às cinza
PAPEL_CINZA = "A6A6A6"           # fios guia das grades e divisória interna (dislexia)
PAPEL_CINZA_ANOTACAO = "8C8C8C"   # linhas de anotação e intercorrências
PAPEL_CINZA_SECAO = "808080"      # fio sob título de seção da evolução
# fundos da ficha-cola (opção A, aprovada em 07/11/2026): só cinza, sempre atrás de texto preto
PAPEL_CINZA_FAIXA = "D0D0D0"      # faixa dos títulos (CONTROLES, PRESCRIÇÃO, PENDÊNCIAS, EXAME FÍSICO...)
PAPEL_CINZA_SUB = "E0E0E0"        # faixa dos subtítulos e cabeçalho dos quadros do exame físico
PAPEL_CINZA_ZEBRA = "EFEFEF"      # linha sim, linha não nas grades; coluna de rótulo da prescrição

# ── espessura dos fios (w:sz, em 1/8 pt) ─────────────────────────────────────
FIO_GUIA = 2      # 0,25 pt
FIO_SECAO = 4     # 0,5 pt
FIO_TITULO = 8    # 1 pt
FIO_CAIXA = 12    # 1,5 pt

# ── página (cm) ─────────────────────────────────────────────────────────────
A4_CURTO, A4_LONGO = 21.0, 29.7
MARGEM_EVOLUCAO_LATERAL, MARGEM_EVOLUCAO_VERTICAL = 2.0, 1.8
MARGEM_FICHA_LATERAL, MARGEM_FICHA_TOPO, MARGEM_FICHA_PE = 1.0, 0.8, 0.7
DISTANCIA_CABECALHO = 0.3
FOLGA_MEDICAO = 1.5   # somada ao pé só na medição: o Word renderiza mais alto que o LibreOffice
MARGEM_ADMISSAO_ESQ, MARGEM_ADMISSAO_DIR, MARGEM_ADMISSAO_VERTICAL = 1.25, 1.34, 2.5

# ── evolução: espaço entre as linhas (pt) e recuo (cm) ───────────────────────
EVOLUCAO_APOS_CABECALHO = 6                        # depois da linha "idade · dia de UTI · evolução · data"
EVOLUCAO_ANTES_SECAO, EVOLUCAO_APOS_SECAO = 7, 2   # em volta do título de cada seção
EVOLUCAO_APOS_LINHA = 0.5                          # depois de cada linha de texto
EVOLUCAO_SECAO_VAZIA = 4                           # altura da linha que separa dois títulos seguidos (seção sem texto)
EVOLUCAO_RECUO_ITEM = 0.5                          # linha numerada ou com traço: o texto alinha depois do marcador
EVOLUCAO_RECUO_PLANO, EVOLUCAO_MARCADOR_PLANO = 0.9, 0.4   # traço dentro de um item do Plano

# ── grade da ficha-cola (cm) ────────────────────────────────────────────────
LARGURA_UTIL = 27.7                   # W
COL_CONTROLES, COL_PRESCRICAO = 8.3, 11.0   # WL, WM (WR = o resto)
CAIXA_LEITO, CABECALHO_DIREITA = 2.0, 4.4
FAIXA_EXAME = COL_CONTROLES + COL_PRESCRICAO   # faixa de baixo: EXAME FÍSICO sob as colunas 1 e 2
QUADRO_EXAME, VAO_EXAME = 6.2, 0.2    # 3 quadros do exame por linha e o vão entre eles
RX_ROTULO = 2.35
