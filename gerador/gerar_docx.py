#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerar_docx.py — gera os dois Word do plantão a partir de UM arquivo JSON.

  1. DD-MM-AA-utiN-evolucoes-<turno>.docx   (retrato, um leito depois do outro)
     O que passa de um dia para o outro (`leito.prontuario`, da evolução anterior) e os blocos do dia, na ordem do
     docs/BRIEFING.md. O desenho está em gerador/modelos/evolucao.docx; aqui ele só é preenchido (docxtpl).
  2. DD-MM-AA-utiN-ficha-cola-<turno>.docx  (paisagem, 1 FOLHA por leito) + .pdf
     Modelo aprovado em 12/10/2026: gerador/ficha_cola.py, a partir do bloco `ficha` de cada leito.

Fonte Times New Roman; destaque só por negrito (rótulos, flags, alertas). Sem cor.
Toda conta (Máx - Mín, flags, balanço) vem do motor:
skills/sasi-ingest-export/scripts/build_passagem.py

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
Saída: 0 = ok; 2 = JSON sem bloco `ficha`, que não passou na validação, ou sem LibreOffice (sem --sem-ajuste);
3 = algum leito não coube em 1 folha; 4 = a conferência achou erro.
Contrato do JSON: gerador/schema-plantao.md
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entrega  # noqa: E402
import motor  # noqa: E402

from docxtpl import DocxTemplate, RichText  # noqa: E402

MODELO = Path(__file__).resolve().parent / "modelos" / "evolucao.docx"
DIA_DA_ABERTURA = re.compile(r"\b\d{1,3}\s*[°ºªo]?(?=\s+dia\b)|(?<=\bD)\d{1,3}\b", re.I)  # "02° dia de internação", "D2"
FLAG = re.compile(r"(\[[^\]]*x [<>][^\]]*\]|\[KDIGO [^\]]*\])")  # "[2x < 65]" e "[KDIGO 2 pelo débito]"


# ── negrito por regra dentro da linha ────────────────────────────────────────
def com_flags(rt, texto):
    for parte in FLAG.split(texto):
        if parte:
            rt.add(parte, bold=bool(FLAG.fullmatch(parte)))


def rotulos_compactos(rt, linha):
    """Linha compacta de sinais vitais + balanço: cada "Rótulo: valor" com o rótulo em negrito, separados por " | "."""
    for i, seg in enumerate(linha.split(" | ")):
        if i:
            rt.add(" | ")
        rotulo_valor(rt, seg)


def rotulo_valor(rt, linha):
    # O rótulo pode ter hora entre parênteses: "Gaso (05/12 00:34):" (05/12/2026: o negrito parava no "00:").
    m = re.match(r"^((?:-\s)?(?:[^:(]|\([^)]*\)){1,40}:)(.*)$", linha)
    if m:
        rt.add(m.group(1), bold=True)
        com_flags(rt, m.group(2))
    else:
        com_flags(rt, linha)


# ── EVOLUÇÕES ────────────────────────────────────────────────────────────────
def abertura_de_hoje(abertura, dia_uti):
    """A abertura com o dia de hoje no dia da UTI (ou da internação, se ela não fala da UTI): "1 dia de febre" fica."""
    hoje = re.search(r"\bD\s*(\d+)", dia_uti) or re.search(r"(\d+)", dia_uti)
    dias = list(DIA_DA_ABERTURA.finditer(abertura))
    trechos = [abertura[m.end():n] for m, n in zip(dias, [m.start() for m in dias[1:]] + [len(abertura)])]
    for alvo in (r"\bUTI\b|intensiva", r"interna"):
        for m, trecho in zip(dias, trechos):
            if hoje and re.search(alvo, trecho, re.I):
                novo = hoje.group(1) + ("" if abertura[m.start() - 1] in "Dd" else "º")
                return abertura[:m.start()] + novo + abertura[m.end():]
    return abertura


def linhas_do_texto(valor):
    """Uma linha por parágrafo; tabulação e recuo da evolução anterior viram um espaço só."""
    texto = valor if isinstance(valor, str) else "\n".join(valor or [])
    return [" ".join(linha.split()) for linha in texto.splitlines() if linha.strip()]


def secoes_do_prontuario(leito):
    """[(título, linhas)] do que passa de um dia para o outro (`leito.prontuario`, lido da evolução anterior), com o
    dia de internação de hoje na abertura. Parte vazia não sai."""
    p = leito.get("prontuario") or {}
    abertura = abertura_de_hoje(" ".join((p.get("abertura") or "").split()), leito.get("dia_uti") or "")
    partes = [(abertura, "diagnosticos"), ("", "antecedentes"), ("Dispositivos:", "dispositivos"), ("Uso:", "uso"),
              ("Exames Complementares:", "exames")]
    secoes = [(titulo, linhas_do_texto(p.get(chave))) for titulo, chave in partes]
    return [(titulo, linhas) for titulo, linhas in secoes if linhas or titulo and titulo == abertura]


def com_prontuario(texto, plantao):
    """O texto do motor com o prontuário de cada leito embaixo do cabeçalho dele, como no Word."""
    for leito in plantao["leitos"]:
        partes = ["\n".join([titulo, *linhas]).strip() for titulo, linhas in secoes_do_prontuario(leito)]
        if partes:
            texto = re.sub(rf"(?m)^LEITO {re.escape(str(leito['leito']))} —.*$",
                           lambda m: "\n\n".join([m.group(), *partes]), texto, count=1)
    return texto


def linha_da_evolucao(titulo, linha, vitais):
    """A linha com o negrito da seção dela."""
    rt = RichText()
    plano, impressao = titulo.startswith("Plano"), titulo.startswith("Impressão")
    m_num = re.match(r"^(\d+\.\s[^:]{1,40}:)(.*)$" if plano else r"^(\d+\.\s)(.*)$", linha)
    if titulo.startswith("Evolução"):
        com_flags(rt, linha)
    elif m_num and (plano or impressao):
        rt.add(m_num.group(1), bold=True); rt.add(m_num.group(2))
    elif plano or impressao:
        rt.add(linha)
    elif vitais:
        rotulos_compactos(rt, linha)
    else:
        rotulo_valor(rt, linha)
    return rt


def cabecalho(leito, meta):
    """A linha sob o nome: a dele ("EVOLUÇÃO DIURNA UTI 2 10/01/26") na evolução completa; idade, dia de UTI, turno e
    data quando só há as seções do dia."""
    turno = {"noturno": "noturna", "diurno": "diurna"}.get(meta.get("turno", ""), meta.get("turno", ""))
    evolucao = " ".join(x for x in ("Evolução", turno, meta.get("unidade")) if x)
    data, rt = meta.get("data", ""), RichText()
    if leito.get("prontuario"):
        rt.add(f"{evolucao.upper()} {re.sub(r'/20(?=[0-9]{2}$)', '/', data)}".strip(), bold=True)
    else:
        rt.add("  ·  ".join(x for x in (leito.get("idade_sexo"), leito.get("dia_uti"), evolucao, data) if x))
    return rt


def gerar_evolucoes(plantao, caminho):
    """Preenche gerador/modelos/evolucao.docx: página, fonte, títulos e divisão entre pacientes são do modelo."""
    plantao, _ = motor.preparar(plantao)  # cru ou preparado, os dias saem certos
    meta = plantao.get("meta", {})
    leitos = []
    for leito in plantao["leitos"]:
        (t_vitais, vitais), *resto = motor.compute_leito(leito, meta)["secoes"]
        do_dia = [(t_vitais, motor.compactar(vitais)), *resto]  # vitais + balanço: um item por linha (29/11/2026)
        leitos.append({
            "titulo": " - ".join(x for x in (str(leito["leito"]).zfill(2), (leito.get("nome") or "").upper()) if x),
            "cabecalho": cabecalho(leito, meta),
            "secoes": [{"titulo": titulo, "linhas": [linha_da_evolucao(titulo, l, titulo == t_vitais)
                                                     for l in linhas if l.strip()]}
                       for titulo, linhas in secoes_do_prontuario(leito) + do_dia]})
    doc = DocxTemplate(MODELO)
    doc.render({"leitos": leitos}, autoescape=True)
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
    plantao = json.loads(Path(a.json).read_text(encoding="utf-8"))
    rodada = entrega.entregar_plantao(plantao, a.saida, ajuste=not a.sem_ajuste)
    if rodada.relatorio:
        print(rodada.relatorio)
    if rodada.relatorio_de_erro:
        print(rodada.relatorio_de_erro, file=sys.stderr)
    sys.exit(rodada.codigo)


if __name__ == "__main__":
    main()
