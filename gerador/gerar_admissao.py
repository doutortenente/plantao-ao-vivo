#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerar_admissao.py — Word da nota de admissão (skills/admissao-uti), no padrão das evoluções reais do Dr.

A4 (decisão de 19/10/2026; antes era Carta), margens esq. 1,25, dir. 1,34, sup. e inf. 2,5 cm, Times New Roman 10,
espaçamento simples. Negrito só nas duas linhas de cabeçalho, na frase "Paciente de...", nos títulos de seção, nos
rótulos em linha, nos rótulos dos sinais vitais, no nome do exame complementar e nos sistemas numerados do plano.
O plano não se parte entre páginas.

Uso:
  python3 gerador/gerar_admissao.py nota.txt saida/            # nome DD-MM-AA-utiN-admissao-leitoLL.docx (do cabeçalho)
  python3 gerador/gerar_admissao.py nota.txt saida/x.docx      # nome escolhido
Depois de gerar: PDF, nº de páginas e a conferência (fonte, tamanho, cor, dose no Uso, "(revisar)", "?", reticências,
nota de leitura e rótulo sem o dado).
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import estilo as E  # noqa: E402
import evolucao_anterior  # noqa: E402
import validar  # noqa: E402

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

PLANO = "Plano terapêutico e Condutas:"
SECOES = ("Dispositivos:", "Uso:", "Sinais Vitais admissão:", "Exame físico:", "Exame Físico Geral:",
          "Exames Complementares:", PLANO)
EM_LINHA = re.compile(r"^(Admissão \([^)]*\):|HPMA:|Antecedentes:|Medicamentos de uso domiciliar:|ALERGIAS:)")
SEM_DADO = re.compile(r"\.\.\.|…|\[ \]|n[ãa]o informad", re.I)
UMA_LINHA_POR_DADO = ("Dispositivos:", "Uso:", "Sinais Vitais admissão:", "Exame físico:", "Exame Físico Geral:")


def gerar(txt, saida, margem=E.MARGEM_ADMISSAO_VERTICAL):
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = E.FONTE; st.font.size = Pt(E.CORPO)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), E.FONTE)
    pf = st.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(0); pf.line_spacing = E.ENTRELINHA_ADMISSAO
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(E.A4_CURTO), Cm(E.A4_LONGO)
    s.left_margin, s.right_margin = Cm(E.MARGEM_ADMISSAO_ESQ), Cm(E.MARGEM_ADMISSAO_DIR)
    s.top_margin = s.bottom_margin = Cm(margem)
    secao, cab = None, 0
    for linha in Path(txt).read_text(encoding="utf-8").rstrip().split("\n"):
        p = doc.add_paragraph()
        if secao == PLANO:
            p.paragraph_format.keep_with_next = True  # plano não se parte entre páginas
        if not linha.strip():
            continue

        def run(t, negrito=False):
            r = p.add_run(t); r.bold = negrito
            r.font.name = E.FONTE; r.font.size = Pt(E.CORPO)

        if linha.strip() in SECOES:
            secao = linha.strip(); run(linha.strip(), True)
            if secao == PLANO:
                p.paragraph_format.keep_with_next = True
            continue
        if cab < 2:  # "LL - NOME" e "ADMISSÃO UTI N - DD-MM-AA"
            cab += 1; run(linha, True); continue
        if linha.startswith("Paciente de"):
            run(linha, True); continue
        m = None
        if secao is None:
            m = EM_LINHA.match(linha)
        elif secao == "Sinais Vitais admissão:":
            m = re.match(r"^[^:]{1,10}:", linha)
        elif secao == "Exames Complementares:" and linha.startswith("- "):
            m = re.match(r"^- [^:]{1,80}:", linha)
        elif secao == PLANO:
            m = re.match(r"^\d+\. [^:]{1,40}:", linha)
            if not m and re.match(r"^\d+\. ", linha):
                run(linha, True); continue
        if m:
            run(m.group(0), True); run(linha[m.end():])
        else:
            run(linha)
    doc.save(saida)


def nome_do_cabecalho(txt):
    """'02 - NOME' + 'ADMISSÃO UTI 2 - 10-10-26' (ou '10/10/26 NOTURNO') -> '10-10-26-uti2-admissao-leito02.docx'."""
    linhas = [l for l in Path(txt).read_text(encoding="utf-8").splitlines() if l.strip()][:2]
    m1 = re.match(r"^\s*(\d{1,3})\s*[-–—]", linhas[0]) if linhas else None
    m2 = re.search(r"UTI\s*(\d+)\s*[-–—]\s*(\d{2})[-/](\d{2})[-/](\d{2,4})", linhas[1]) if len(linhas) > 1 else None
    if not (m1 and m2):
        return None
    return f"{m2.group(2)}-{m2.group(3)}-{m2.group(4)[-2:]}-uti{m2.group(1)}-admissao-leito{m1.group(1).zfill(2)}.docx"


def _rotulo_vazio(txt, seguinte, secao):
    """O título ou o rótulo está sem o dado? Ele pode vir na linha de baixo, menos nas seções de uma linha por dado."""
    if not txt.endswith(":"):
        return False
    if txt not in SECOES and secao in UMA_LINHA_POR_DADO:
        return True
    return (not seguinte or seguinte in SECOES or bool(EM_LINHA.match(seguinte)) or seguinte.startswith("Peso:")
            or bool(re.match(r"\d+\. ", txt) and re.match(r"\d+\. ", seguinte)))


def conferir_admissao(docx):
    """Erros de fonte/tamanho/cor/texto + nº de páginas (ou None sem LibreOffice)."""
    import conferir
    erros, _ = conferir.conferir_docx(docx, {E.CORPO})
    secao = None
    sem_dado = (validar.DUVIDA, SEM_DADO, conferir.NOTA_DE_LEITURA)
    linhas = [t.strip() for t in conferir._texto_paragrafos(Document(str(docx))) if t.strip()]
    for txt, seguinte in zip(linhas, linhas[1:] + [""]):
        if txt in SECOES:
            secao = txt
        elif secao == "Uso:" and evolucao_anterior.tem_dose(txt):
            erros.append(f"{Path(docx).name}: no Uso ficam nome e data; a dose vai no Plano: {txt[:80]}")
        achado = "linha ou valor" if any(padrao.search(txt) for padrao in sem_dado) else \
            "rótulo" if _rotulo_vazio(txt, seguinte, secao) else None
        if achado:
            erros.append(f"{Path(docx).name}: na admissão, {achado} sem dado fica de fora e vai para o Conferir "
                         f"(docs/BRIEFING.md, Admissão): {txt[:80]}")
    n = None
    if (shutil.which("soffice") or shutil.which("libreoffice")) and shutil.which("pdfinfo"):
        import office
        n = conferir.paginas(office.para_pdf(docx))
    return erros, n


def main():
    ap = argparse.ArgumentParser(description="Gera o Word da nota de admissão.")
    ap.add_argument("nota"); ap.add_argument("saida")
    ap.add_argument("--margem", type=float, default=E.MARGEM_ADMISSAO_VERTICAL, help="sup./inf. em cm")
    a = ap.parse_args()
    destino = Path(a.saida)
    if destino.suffix.lower() != ".docx":
        nome = nome_do_cabecalho(a.nota)
        if not nome:
            sys.exit("ERRO: cabeçalho fora do modelo ('LL - NOME' / 'ADMISSÃO UTI N - DD-MM-AA'); passe o nome .docx")
        destino.mkdir(parents=True, exist_ok=True)
        destino = destino / nome
    import entrega  # a versão anterior (Word e PDF) vai para historico/, como na evolução
    entrega.guardar_anterior(destino.parent, [destino.name, destino.with_suffix(".pdf").name])
    gerar(a.nota, destino, a.margem)
    erros, n = conferir_admissao(destino)
    print(destino)
    if n:
        print(f"{n} página(s)" + (" — se passou de 1, o plano tem de estar inteiro na 2ª" if n > 1 else ""))
    for e in erros:
        print("ERRO: " + e)
    sys.exit(4 if erros else 0)


if __name__ == "__main__":
    main()
