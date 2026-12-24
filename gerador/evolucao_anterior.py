#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evolucao_anterior.py — lê a evolução anterior (.docx ou .txt) e devolve, por leito, o que o plantão copia dela.

  exame_fisico          → cópia literal (o Dr. altera ao "canetar"; só sai o que ficou falso)
  plano_anterior        → o motor alerta droga que o plano mandou suspender e continua prescrita
  laboratorio_anterior  → o anterior da série "anterior -> atual" (labs.py)
  peso_kg, altura_cm    → o peso e a altura (linha "Peso:"), para o JSON do dia
  nome                  → de quem é a evolução ("" se o cabeçalho não diz)
  prontuario            → a parte que passa de um dia para o outro, com o texto igual (abertura, diagnósticos,
                          antecedentes, dispositivos, uso e exames); não vem se a evolução só tem as seções do dia

Leitos: linha "LEITO 99 …" ou "02 - NOME" (formato da admissão). Seções pelos títulos do BRIEFING (e "Exame Físico
Geral" da admissão). Leito sem exame físico reconhecido vira aviso: aí o Claude lê na mão.

Uso: python3 gerador/evolucao_anterior.py anterior.docx   → JSON {"leitos": {...}, "avisos": [...]}
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

LEITO = re.compile(r"^\s*(?:LEITO\s+(\d{1,3})\b|(\d{2,3})\s+[-–—]\s+[A-ZÀ-Ú])")
# onde o nome acaba no cabeçalho: travessão, vírgula, iniciais entre parênteses, idade, "D2 UTI" ou data
FIM_DO_NOME = re.compile(r"\s*[–—]|\s+-|\s*[,;:|·/()]|\s*\b(?:\w*\d|D\?|UTI\b)")
# o que pode vir entre o número do leito e o nome: pontuação, rótulo, idade, sexo, unidade, dia de UTI, data e turno.
# O "?" não entra: no lugar do nome, quer dizer ilegível, e o que vem depois dele não é o nome
ANTES_DO_NOME = re.compile(r"""(?:
    [^\w?]
  | (?:nome(?:\s+do\s+paciente)?|paciente|idade|sexo|unidade)\s*:
  | \w*\d\w*(?:\s*(?:anos?|meses|m[eê]s|dias?|[amf])\b(?!\.))?
  | (?:uti|anos?|meses|masculino|feminino|plant[aã]o|diurno|noturno)\b
  | d\s?\?
  | [mf]\b(?=\s*(?:[–—,;|·/()]|-\s|$))
)*""", re.I | re.X)
SECOES = {
    "exame_fisico": re.compile(r"^exame fisico( geral)?$"),
    "plano_anterior": re.compile(r"^plano terapeutico( e condutas)?$"),
    "laboratorio_anterior": re.compile(r"^laboratorio$"),
}
# a parte que passa de um dia para o outro (evolução completa, 23/12/2026)
ABERTURA = re.compile(r"^\s*paciente\s+d[eo]\b.*\bdia\b.*:\s*$", re.I)
PRONTUARIO = {
    "dispositivos": re.compile(r"^dispositivos$"),
    "uso": re.compile(r"^uso$"),
    "exames": re.compile(r"^exames (complementares|externos)$"),
}
DIAGNOSTICO = re.compile(r"^\s*(?:\d+\s*[.)]|=>)")
SECAO_DO_DIA = re.compile(r"^(sinais vitais|balanco|laboratorio|exame fisico|evolucao|impressao|plano|conduta)\b")
# linha que o motor acrescenta ao Laboratório: é conta, não resultado de exame
CONTA_DO_MOTOR = re.compile(r"^CLCR \(Cockcroft-Gault\):")
# linha "Peso:" que o motor põe no bloco de sinais vitais; a de antes de 23/12/2026 traz "(fonte, data)" depois do kg,
# que se larga. Dentro do exame, do plano e do laboratório, linha que começa com "Peso:" é texto dele e é copiada
PESO = re.compile(r"(?:^|\|\s*)Peso:\s*(\d+(?:,\d+)?)\s*kg(?:\s*\([^)]*\))?"
                  r"(?:\s*\|\s*Altura:\s*(\d+(?:,\d+)?)\s*cm)?")


def _numero(txt):
    v = float(txt.replace(",", "."))
    return int(v) if v.is_integer() else v


def _norm(txt):
    s = unicodedata.normalize("NFD", txt.strip().lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _titulo(linha):
    """Nome da seção se a linha for um título ('Exame físico:'), senão None. Outro título fecha a seção."""
    s = linha.strip()
    if not s.endswith(":") or len(s) > 60 or not s[0].isalpha():
        return None
    base = _norm(s[:-1])
    for chave, rx in SECOES.items():
        if rx.match(base):
            return chave
    return "outra"


def _parte_do_prontuario(linha, parte):
    """(em que parte do prontuário a linha está, se ela é só o título da parte)."""
    if ABERTURA.match(linha):
        return "abertura", False
    base = _norm(linha)
    if base.endswith(":"):
        if SECAO_DO_DIA.match(base):
            return None, True
        for chave, rx in PRONTUARIO.items():
            if rx.match(base[:-1].strip()):
                return chave, parte != chave  # "Exames Externos:" dentro dos exames é texto, não título
    if parte in ("abertura", "diagnosticos") and base:
        return ("diagnosticos" if DIAGNOSTICO.match(linha) else "antecedentes"), False
    return parte, False


def _nome(cabecalho, inicio):
    """O nome escrito no cabeçalho do leito, em qualquer ponto depois do número; "" se não houver."""
    resto = cabecalho[ANTES_DO_NOME.match(cabecalho, inicio).end():]
    nome = FIM_DO_NOME.split(resto, maxsplit=1)[0].strip()
    return nome if any(c.isalpha() for c in nome) else ""


def linhas_do_arquivo(caminho):
    caminho = Path(caminho)
    if caminho.suffix.lower() == ".docx":
        from docx import Document
        doc = Document(str(caminho))
        return [p.text for p in doc.paragraphs]
    try:
        return caminho.read_text(encoding="utf-8-sig").splitlines()  # -sig: tira o BOM do Bloco de Notas
    except UnicodeDecodeError:  # .txt salvo no Windows como ANSI
        return caminho.read_text(encoding="cp1252").splitlines()


def ler(linhas):
    """{leito: {nome ("" se não houver), exame_fisico, plano_anterior, laboratorio_anterior, peso_kg, altura_cm e
    prontuario (se houver)}}, avisos."""
    leitos, avisos = {}, []
    atual, secao, parte = None, None, None
    for linha in linhas:
        m = LEITO.match(linha)
        if m:
            atual = (m.group(1) or m.group(2)).zfill(2)
            leitos[atual] = {"nome": _nome(linha, m.end(m.lastindex)), **{k: [] for k in SECOES}}
            secao = parte = None
            continue
        if atual is None:
            continue
        parte, so_titulo = _parte_do_prontuario(linha, parte)
        if parte and not so_titulo and linha.strip():
            prontuario = leitos[atual].setdefault("prontuario", {
                "abertura": "", "diagnosticos": [], "antecedentes": [], **{k: [] for k in PRONTUARIO}})
            if parte == "abertura":
                prontuario["abertura"] = linha.strip()
            else:
                prontuario[parte].append(linha.rstrip())
        mp = None if secao else PESO.search(linha.strip())
        if mp:
            leitos[atual]["peso_kg"] = _numero(mp.group(1))
            if mp.group(2):
                leitos[atual]["altura_cm"] = _numero(mp.group(2))
            continue
        t = _titulo(linha)
        if t:
            secao = t if t != "outra" else None
            continue
        if secao and linha.strip():
            if secao == "laboratorio_anterior" and CONTA_DO_MOTOR.match(linha.strip()):
                continue
            leitos[atual][secao].append(linha.strip())
    for n, dados in leitos.items():
        if not dados["exame_fisico"]:
            avisos.append(f"L{n}: exame físico da evolução anterior não reconhecido — copiar na mão")
        if not dados["plano_anterior"]:
            avisos.append(f"L{n}: plano da evolução anterior não reconhecido — o alerta de suspensos não roda")
    if not leitos:
        avisos.append("nenhum leito reconhecido na evolução anterior (cabeçalho 'LEITO XX' ou 'XX - NOME')")
    return leitos, avisos


def main():
    leitos, avisos = ler(linhas_do_arquivo(sys.argv[1]))
    print(json.dumps({"leitos": leitos, "avisos": avisos}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
