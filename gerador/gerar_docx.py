#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerar_docx.py — gera os dois Word do plantão a partir de UM arquivo JSON.

  1. DD-MM-AA-utiN-evolucoes-<turno>.docx   (retrato, 1 leito por página)
     A evolução completa, na ordem do docs/BRIEFING.md.
  2. DD-MM-AA-utiN-ficha-cola-<turno>.docx  (paisagem, 1 FOLHA por leito) + .pdf
     Modelo aprovado em 12/10/2026: gerador/ficha_cola.py, a partir do bloco `ficha` de cada leito.

Fonte Times New Roman; destaque só por negrito (rótulos, flags, alertas). Sem cor.
Toda conta (Máx - Mín, flags, balanço) vem do motor:
gerador/motor/evolucao.py

Uso:
  python3 gerador/gerar_docx.py plantao.json --saida pasta/
  python3 gerador/gerar_docx.py plantao.json --saida pasta/ --sem-ajuste   # não mede no LibreOffice

O ajuste (padrão) mede cada leito no LibreOffice para a ficha caber em 1 folha. Sem ajuste, a ficha sai com
6 linhas de anotação, 6 de intercorrências e o exame físico normal em 10 pt, e pode estourar.
Com --sem-ajuste a ficha ainda é medida uma vez com a folga de 1,5 cm (o Word desenha mais alto que o LibreOffice):
passou de 1 folha por leito, é erro. Sem LibreOffice, --sem-ajuste gera os Word mas a conferência dá erro (sem PDF
nem contagem de páginas não se entrega).
A sequência mora em gerador/entrega.py (entregar_plantao): antes de gerar roda gerador/validar.py (erro = não gera); no
fim, gerador/conferir.py (fonte, tamanho, cor, texto proibido, 1 folha por leito, PNG de cada página); a versão anterior
vai para historico/, e o rascunho do chat, com o diff por leito na tela, para mensagem.md. Os ALERTA (segurança) saem no
topo do Conferir. Este arquivo só desenha a evolução, dá nome aos arquivos e atende o comando.
Saída: 0 = ok; 2 = arquivo que não é JSON, JSON sem bloco `ficha`, que não passou na validação, ou sem LibreOffice (sem --sem-ajuste);
3 = algum leito não coube em 1 folha; 4 = a conferência achou erro.
Contrato do JSON: gerador/schema-plantao.md
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contrato  # noqa: E402
import entrega  # noqa: E402
import estilo as E  # noqa: E402
import motor  # noqa: E402

from docx import Document  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

FONTE = E.FONTE
TAM = E.CORPO
FLAG = re.compile(r"(\[[^\]]*x [<>][^\]]*\]|\[KDIGO [^\]]*\])")  # "[2x < 65]" e "[KDIGO 2 pelo débito]"


# ── utilidades de formatação ─────────────────────────────────────────────────
def base(doc, entrelinha=E.ENTRELINHA_EVOLUCAO):
    st = doc.styles["Normal"]
    st.font.name = FONTE
    st.font.size = Pt(TAM)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONTE)
    pf = st.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(0); pf.line_spacing = entrelinha


def T(p, texto, negrito=False, tam=None):
    r = p.add_run(texto)
    r.bold = negrito
    r.font.size = Pt(tam or TAM)
    return r


def com_flags(p, texto, tam=None):
    for parte in FLAG.split(texto):
        if parte:
            if FLAG.fullmatch(parte):
                T(p, parte, True, tam)
            else:
                T(p, parte, False, tam)


def filete(p, sz=6, cor=E.PAPEL_TINTA):
    pPr = p._p.get_or_add_pPr()
    b = OxmlElement("w:pBdr"); e = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", str(sz)), ("space", "1"), ("color", cor)):
        e.set(qn("w:" + k), v)
    b.append(e); pPr.append(b)


def rotulos_compactos(p, linha, tam=None):
    """Linha compacta de sinais vitais + balanço: cada "Rótulo: valor" com o rótulo em negrito, separados por " | "."""
    for i, seg in enumerate(linha.split(" | ")):
        if i:
            T(p, " | ", False, tam)
        rotulo_valor(p, seg, tam)


def rotulo_valor(p, linha, tam=None):
    # O rótulo pode ter hora entre parênteses: "Gaso arterial (05/12 00:34):". Hora no meio da frase ("às 10:30") não é
    # fim de rótulo: são dois-pontos entre dígitos.
    m = re.match(r"^(-\s)?((?:[^:(]|\([^)]*\)){1,40})(?:(?<!\d):|:(?!\d))(.*)$", linha)
    if m:
        T(p, (m.group(1) or "") + m.group(2) + ":", True, tam)
        com_flags(p, m.group(3), tam)
    else:
        com_flags(p, linha, tam)


# ── EVOLUÇÕES ────────────────────────────────────────────────────────────────
def _escrever_linha(q, qual, l):
    """Recuo e negrito de uma linha da seção `qual` (o id que o motor dá)."""
    pf = q.paragraph_format
    if l.startswith("=>"):  # subitem da linha de cima
        pf.left_indent = Cm(1.3); pf.first_line_indent = Cm(-0.4)
        com_flags(q, l)
        return
    if qual == "conduta" and l.startswith("- "):
        pf.left_indent = Cm(0.9); pf.first_line_indent = Cm(-0.4)
    elif re.match(r"^(\d+\.\s|-\s)", l):
        pf.left_indent = Cm(0.5); pf.first_line_indent = Cm(-0.5)
    if qual in ("conduta", "impressao"):
        m = re.match(r"^(\d+\.\s[^:]{1,40}:)(.*)$" if qual == "conduta" else r"^(\d+\.\s)(.*)$", l)
        if m:
            T(q, m.group(1), True); T(q, m.group(2))
        else:
            T(q, l)
    elif qual in ("abertura", "evolucao"):
        com_flags(q, l)
    elif qual in ("antecedentes", "vitais"):
        rotulos_compactos(q, l)
    else:
        rotulo_valor(q, l)


def gerar_evolucoes(plantao, caminho):
    plantao, _ = motor.preparar(plantao)  # cru ou preparado, os dias saem certos
    meta = plantao.get("meta", {})
    doc = Document(); base(doc)
    s = doc.sections[0]
    s.page_height, s.page_width = Cm(E.A4_LONGO), Cm(E.A4_CURTO)
    s.left_margin = s.right_margin = Cm(E.MARGEM_EVOLUCAO_LATERAL)
    s.top_margin = s.bottom_margin = Cm(E.MARGEM_EVOLUCAO_VERTICAL)
    for i, leito in enumerate(plantao["leitos"]):
        r = motor.compute_leito(leito, meta)
        paciente, titulo_da_evolucao = r["cabecalho"]
        p = doc.add_paragraph()
        if i:
            p.paragraph_format.page_break_before = True
        T(p, paciente, True, tam=TAM)
        p2 = doc.add_paragraph()
        T(p2, titulo_da_evolucao)
        filete(p2, E.FIO_TITULO); p2.paragraph_format.space_after = Pt(6)
        for qual, titulo, linhas in r["secoes"]:
            if qual == "vitais":  # um item por linha, com o débito na linha da diurese
                linhas = motor.compactar(linhas)
            linhas = [l.strip() for l in linhas if l.strip()]
            if titulo:
                h = doc.add_paragraph()
                h.paragraph_format.space_before = Pt(7); h.paragraph_format.space_after = Pt(2)
                h.paragraph_format.keep_with_next = True
                T(h, titulo, True, tam=TAM); filete(h, E.FIO_SECAO, E.PAPEL_CINZA_SECAO)
            if not linhas:  # seção sem fonte (Eventos): só o título, para ele escrever.
                # O parágrafo vazio de 4 pt separa o fio deste título do fio do próximo (o Word junta os dois).
                vazio = doc.add_paragraph().paragraph_format
                vazio.line_spacing = Pt(4); vazio.space_before = vazio.space_after = Pt(0)
                continue
            for n, l in enumerate(linhas):
                q = doc.add_paragraph(); q.paragraph_format.space_after = Pt(0.5)
                if qual == "antecedentes" and not n:  # bloco sem título: o vão que o título daria
                    q.paragraph_format.space_before = Pt(7)
                _escrever_linha(q, qual, l)
    doc.save(caminho)


def nome_arquivo(meta, classe, tipo):
    """Padrão DD-MM-AA-utiN-<classe>.<tipo>, ex.: 11-10-26-uti2-ficha-cola-diurno.docx"""
    d = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", meta.get("data", ""))
    data = f"{int(d.group(1)):02d}-{int(d.group(2)):02d}-{d.group(3)[-2:]}" if d else "sem-data"
    uti = re.sub(r"\s+", "", meta.get("unidade", "uti")).lower()
    return f"{data}-{uti}-{classe}.{tipo}"


def main():
    ap = argparse.ArgumentParser(description="Gera evolução + ficha-cola (.docx) do plantão.")
    ap.add_argument("json")
    ap.add_argument("--saida", default="saida")
    ap.add_argument("--sem-ajuste", action="store_true")
    a = ap.parse_args()
    plantao = contrato.ler_arquivo(a.json)
    rodada = entrega.entregar_plantao(plantao, a.saida, ajuste=not a.sem_ajuste)
    if rodada.relatorio:
        print(rodada.relatorio)
    if rodada.relatorio_de_erro:
        print(rodada.relatorio_de_erro, file=sys.stderr)
    sys.exit(rodada.codigo)


if __name__ == "__main__":
    main()
