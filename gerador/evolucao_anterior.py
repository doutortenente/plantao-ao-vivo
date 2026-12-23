#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evolucao_anterior.py — lê a evolução anterior (.docx ou .txt) e devolve, por leito, o que o plantão copia dela.

  exame_fisico          → cópia literal (o Dr. altera ao "canetar"; só sai o que ficou falso)
  plano_anterior        → o motor alerta droga que o plano mandou suspender e continua prescrita
  laboratorio_anterior  → o anterior da série "anterior -> atual" (labs.py)
  peso_kg, altura_cm    → o peso e a altura (linha "Peso:"), para o JSON do dia
  nome                  → de quem é a evolução ("" se o cabeçalho não diz); `do_paciente` só entrega os dados acima
                          quando o nome é o do mesmo paciente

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
CONECTIVOS = {"DA", "DE", "DO", "DAS", "DOS"}  # o "E" fica de fora: pode ser inicial
SECOES = {
    "exame_fisico": re.compile(r"^exame fisico( geral)?$"),
    "plano_anterior": re.compile(r"^plano terapeutico( e condutas)?$"),
    "laboratorio_anterior": re.compile(r"^laboratorio$"),
}
# linha que o motor acrescenta ao Laboratório: é conta, não resultado de exame
CONTA_DO_MOTOR = re.compile(r"^CLCR \(Cockcroft-Gault\):")
# linha "Peso:" que o motor põe no bloco; a de antes de 23/12/2026 traz "(fonte, data)" depois do kg, que se larga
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
    """{leito: {nome ("" se não houver), exame_fisico, plano_anterior, laboratorio_anterior, peso_kg e altura_cm
    (se houver)}}, avisos."""
    leitos, avisos = {}, []
    atual, secao = None, None
    for linha in linhas:
        m = LEITO.match(linha)
        if m:
            atual = (m.group(1) or m.group(2)).zfill(2)
            leitos[atual] = {"nome": _nome(linha, m.end(m.lastindex)), **{k: [] for k in SECOES}}
            secao = None
            continue
        if atual is None:
            continue
        mp = PESO.search(linha.strip())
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


def _pedacos(nome):
    """(pedaços com 3 letras ou mais, na ordem; pedaços curtos: iniciais e "SA"), sem acento nem conectivo."""
    todos = [p for p in re.findall(r"[A-Z]+", _norm(nome or "").upper()) if p not in CONECTIVOS]
    return [p for p in todos if len(p) >= 3], {p for p in todos if len(p) < 3}


def _situacao(nome_a, nome_b):
    longos_a, curtos_a = _pedacos(nome_a)
    longos_b, curtos_b = _pedacos(nome_b)
    if not longos_a or not longos_b:
        return "sem_nome"
    if longos_a == longos_b and curtos_a == curtos_b:
        return "mesmo"
    if not set(longos_a) & set(longos_b):
        return "outro"
    menor, curtos, maior, curtos_maior = longos_a, curtos_a, longos_b, curtos_b
    if (len(longos_b), len(curtos_b)) < (len(longos_a), len(curtos_a)):
        menor, curtos, maior, curtos_maior = longos_b, curtos_b, longos_a, curtos_a
    if len(menor) < 2 or [p for p in maior if p in menor] != menor:
        return "duvida"
    # cada inicial do nome mais curto abrevia um pedaço do mais longo que ainda não casou; senão é outro nome do meio
    sobra = (set(maior) - set(menor)) | curtos_maior
    casa = all(c in curtos_maior or (len(c) == 1 and any(p.startswith(c) for p in sobra)) for c in curtos)
    return "mesmo" if casa else "duvida"


def do_paciente(registro, nome, confirmado=None):
    """(o que pode ser copiado do registro de `ler`, situacao): o registro só sai se o paciente é o mesmo; senão, {}.

    situacao, tirada do nome e nunca do leito:
      "mesmo"     nomes iguais, ou o mais curto cabe inteiro no mais longo, com 2 pedaços ou mais, na mesma ordem
      "outro"     nenhum pedaço em comum
      "duvida"    coincidem só em parte
      "sem_nome"  um dos dois não tem nome legível
    confirmado: True (alguém conferiu) libera "duvida" e "sem_nome", nunca "outro"; False é sempre "outro"."""
    situacao = "outro" if confirmado is False else _situacao(registro.get("nome"), nome)
    if confirmado and situacao != "outro":
        situacao = "mesmo"
    return (registro if situacao == "mesmo" else {}), situacao


def main():
    leitos, avisos = ler(linhas_do_arquivo(sys.argv[1]))
    print(json.dumps({"leitos": leitos, "avisos": avisos}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
