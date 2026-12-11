#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerar_docx.py — gera os dois Word do plantão a partir de UM arquivo JSON.

  1. DD-MM-AA-utiN-evolucoes-<turno>.docx   (retrato, 1 leito por página)
     Só os blocos que mudam no dia, na ordem do docs/BRIEFING.md.
  2. DD-MM-AA-utiN-ficha-cola-<turno>.docx  (paisagem, 1 FOLHA por leito) + .pdf
     Modelo aprovado em 12/10/2026: ficha_cola.py, a partir do bloco `ficha` de cada leito.

Fonte Times New Roman; destaque só por negrito (rótulos, flags, alertas). Sem cor.
Toda conta (Máx - Mín, flags, balanço) vem do motor:
plantao_ao_vivo/motor/build_passagem.py

Uso:
  uv run python -m plantao_ao_vivo.gerador.gerar_docx plantao.json --saida pasta/
  uv run python -m plantao_ao_vivo.gerador.gerar_docx plantao.json --saida pasta/ --sem-ajuste   # não mede no LibreOffice

O ajuste (padrão) mede cada leito no LibreOffice para a ficha caber em 1 folha. Sem ajuste, a ficha sai com
6 linhas de anotação, 6 de intercorrências e o exame físico normal em 10 pt, e pode estourar.
Com --sem-ajuste a ficha ainda é medida uma vez com a folga de 1,5 cm (o Word desenha mais alto que o LibreOffice):
passou de 1 folha por leito, é erro. Sem LibreOffice, --sem-ajuste gera os Word mas a conferência dá erro (sem PDF
nem contagem de páginas não se entrega).
A sequência inteira (validar, gerar, calcular, conferir, entregar) mora em plantao_ao_vivo/etapas.py; o `kedro run`
chama as mesmas funções. Antes de gerar roda contrato/validar.py (erro = não gera). No fim roda gerador/conferir.py (fonte, tamanho, cor,
texto proibido, 1 folha por leito, PNG de cada página) e entrega/entrega.py (versão anterior em historico/, diff por
leito e o rascunho do chat em mensagem.md). Os ALERTA (segurança) saem no topo do Conferir.
Saída: 0 = ok; 2 = JSON sem bloco `ficha`, que não passou na validação, ou sem LibreOffice (sem --sem-ajuste);
3 = algum leito não coube em 1 folha; 4 = a conferência achou erro.
Contrato do JSON: docs/schema-plantao.md
"""
import argparse
import re
import sys

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from plantao_ao_vivo.gerador import conferir
from plantao_ao_vivo.gerador import estilo as E
from plantao_ao_vivo.motor import build_passagem as motor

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
    # O rótulo pode ter hora entre parênteses: "Gaso (05/12 00:34):" (05/12/2026: o negrito parava no "00:").
    m = re.match(r"^(-\s)?((?:[^:(]|\([^)]*\)){1,40}):(.*)$", linha)
    if m:
        T(p, (m.group(1) or "") + m.group(2) + ":", True, tam)
        com_flags(p, m.group(3), tam)
    else:
        com_flags(p, linha, tam)


# ── EVOLUÇÕES ────────────────────────────────────────────────────────────────
def gerar_evolucoes(plantao, caminho):
    meta = plantao.get("meta", {})
    doc = Document(); base(doc)
    s = doc.sections[0]
    s.page_height, s.page_width = Cm(E.A4_LONGO), Cm(E.A4_CURTO)
    s.left_margin = s.right_margin = Cm(E.MARGEM_EVOLUCAO_LATERAL)
    s.top_margin = s.bottom_margin = Cm(E.MARGEM_EVOLUCAO_VERTICAL)
    for i, leito in enumerate(plantao["leitos"]):
        r = motor.compute_leito(leito, meta)
        p = doc.add_paragraph()
        if i:
            p.paragraph_format.page_break_before = True
        T(p, f"LEITO {leito['leito']}  ", True, tam=TAM)
        T(p, leito.get("nome", ""), True, tam=TAM)
        p2 = doc.add_paragraph()
        info = [leito.get("idade_sexo"), leito.get("dia_uti"),
                f"Evolução {({'noturno': 'noturna', 'diurno': 'diurna'}).get(meta.get('turno', ''), meta.get('turno', ''))} {meta.get('unidade', '')}".strip(), meta.get("data")]
        T(p2, "  ·  ".join(x for x in info if x))
        filete(p2, E.FIO_TITULO); p2.paragraph_format.space_after = Pt(E.EVOLUCAO_APOS_CABECALHO)
        for n_sec, (titulo, linhas) in enumerate(r["secoes"]):
            if n_sec == 0:  # sinais vitais + balanço: um item por linha (29/11/2026)
                linhas = motor.compactar(linhas)
            h = doc.add_paragraph()
            h.paragraph_format.space_before = Pt(E.EVOLUCAO_ANTES_SECAO)
            h.paragraph_format.space_after = Pt(E.EVOLUCAO_APOS_SECAO)
            h.paragraph_format.keep_with_next = True
            T(h, titulo, True, tam=TAM); filete(h, E.FIO_SECAO, E.PAPEL_CINZA_SECAO)
            if not any(l.strip() for l in linhas):  # seção sem fonte (Eventos): só o título, para ele escrever.
                # O parágrafo vazio (4 pt) separa o fio deste título do fio do próximo (o Word junta os dois).
                vazio = doc.add_paragraph().paragraph_format
                vazio.line_spacing = Pt(E.EVOLUCAO_SECAO_VAZIA); vazio.space_before = vazio.space_after = Pt(0)
                continue
            plano = titulo.startswith("Plano")
            for l in linhas:
                if not l.strip():
                    continue
                q = doc.add_paragraph(); q.paragraph_format.space_after = Pt(E.EVOLUCAO_APOS_LINHA)
                if re.match(r"^(\d+\.\s|-\s)", l):
                    q.paragraph_format.left_indent = Cm(E.EVOLUCAO_RECUO_ITEM)
                    q.paragraph_format.first_line_indent = Cm(-E.EVOLUCAO_RECUO_ITEM)
                if plano and l.startswith("- "):
                    q.paragraph_format.left_indent = Cm(E.EVOLUCAO_RECUO_PLANO)
                    q.paragraph_format.first_line_indent = Cm(-E.EVOLUCAO_MARCADOR_PLANO)
                m_num = re.match(r"^(\d+\.\s[^:]{1,40}:)(.*)$", l) if plano else re.match(r"^(\d+\.\s)(.*)$", l)
                if titulo.startswith(("Evolução",)):
                    com_flags(q, l)
                elif m_num and (plano or titulo.startswith("Impressão")):
                    T(q, m_num.group(1), True); T(q, m_num.group(2))
                elif plano or titulo.startswith("Impressão"):
                    T(q, l)
                elif n_sec == 0:
                    rotulos_compactos(q, l)
                else:
                    rotulo_valor(q, l)
    doc.save(caminho)


def nome_arquivo(meta, classe, tipo):
    """Padrão DD-MM-AA-utiN-<classe>.<tipo>, ex.: 11-10-26-uti2-ficha-cola-diurno.docx"""
    d = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", meta.get("data", ""))
    data = f"{int(d.group(1)):02d}-{int(d.group(2)):02d}-{d.group(3)[-2:]}" if d else "sem-data"
    uti = re.sub(r"\s+", "", meta.get("unidade", "uti")).lower()
    return f"{data}-{uti}-{classe}.{tipo}"


def main():
    from plantao_ao_vivo import etapas  # aqui dentro: o etapas.py importa este módulo
    ap = argparse.ArgumentParser(description="Gera evolução + ficha-cola (.docx) do plantão.")
    ap.add_argument("json")
    ap.add_argument("--saida", default="saida")
    ap.add_argument("--sem-ajuste", action="store_true")
    a = ap.parse_args()
    try:
        plantao = etapas.ler(a.json)
        pronto, avisos_validacao = etapas.validar(plantao)
        gerado = etapas.gerar(pronto, a.saida, a.sem_ajuste)
        if not gerado["pdf"]:
            print("AVISO: sem LibreOffice, o PDF da ficha-cola não foi gerado.", file=sys.stderr)
        print(gerado["evolucoes"]); print(gerado["ficha"])
        texto, avisos_motor = etapas.calcular(plantao)
        avisos = etapas.juntar_avisos(avisos_validacao, avisos_motor)
        if avisos:
            print("\nRodapé (conferir — fora do bloco):")
            for w in avisos:
                print("- " + w)
        conferido = etapas.conferir(pronto, gerado, a.sem_ajuste)
        print(conferir.relatorio(conferido["erros"], conferido["avisos"], conferido["pngs"]))
        entregue = etapas.entregar(pronto, texto, avisos, gerado, conferido)
        for linha in entregue["mudou"]:
            print(linha)
        print(f"Rascunho do chat: {entregue['mensagem']}")
        etapas.liberar(gerado, conferido)
    except etapas.Parou as parou:
        print(parou, file=sys.stderr)
        sys.exit(parou.codigo)


if __name__ == "__main__":
    main()
