#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_passagem.py — motor determinístico do plantão (UTI adulto)
================================================================
O LLM lê a letra da enfermagem; este script faz TODA a conta.
Formato de saída: docs/BRIEFING.md (fonte única do formato).

O que o motor garante
  - Máx - Mín de cada sinal vital, com " - " (nunca "–"), máximo primeiro.
  - Contagem de flags com desigualdade estrita, colchete só quando >= 1.
  - Balanço = soma das CÉLULAS (ganhos - perdas). O total escrito à mão
    só serve de conferência; divergência vai para o rodapé, nunca para o bloco.
  - Item de balanço fora do dicionário não entra na conta e vira aviso.
  - Valor ilegível ("?") não entra no Máx - Mín e vira aviso.
  - Nada de explicação dentro do bloco clínico: observação vai para os avisos.
  - Cruzamentos de segurança (checagens.py): alergia × prescrição, TEV, duplicidade, droga
    suspensa no plano anterior. Saem como "ALERTA: …" no topo dos avisos.
  - Dias (preparar): ATB escrito "(I: 30/12)" ou "(D?, I: 30/12)" vira "(D2, I: 30/12)" — dia de
    início = D0; dia de UTI sai de `admissao_uti` — dia da admissão = D1 (decisão de 19/10/2026).
    D escrito à mão que diverge da conta é corrigido e vira aviso.

Uso
  uv run python -m plantao_ao_vivo.motor.build_passagem --demo
  uv run python -m plantao_ao_vivo.motor.build_passagem --file plantao.json      # {"meta":{..},"leitos":[..]} ou 1 leito
  uv run python -m plantao_ao_vivo.motor.build_passagem --json '{...}'
  cat plantao.json | uv run python -m plantao_ao_vivo.motor.build_passagem

Entrada (por leito) — ver docs/schema-plantao.md para o contrato completo
  {
    "leito": "01", "nome": "Fulano de Tal", "iniciais": "FT",
    "dia_internacao": "4º", "turno": "diurno",
    "vitais": {"PAS": [146, 126, "?", 122], "PAD": {"max": 94, "min": 71, "flag": 0}, ...},
    "sup_o2": "AA" | "VM por TQT, PCV, PEEP 7, FiO2 40 %",
    "dieta": "geral VO",
    "ganhos": [{"nome": "dieta VO", "serie": [200, 200]}, {"nome": "soro EV", "ml": 430}],
    "perdas": [{"nome": "diurese", "serie": [200, 300]}, {"nome": "UF", "ml": 1880}],
    "conferencia_enfermagem": {"ganhos": 1840, "perdas": 1300, "bh": 540},
    "evacuacao": "ausente (última 08/10)",
    "outros_balanco": ["Noradrenalina: 7 => 5 => 2,5 ml/h"],
    "laboratorio": ["HB: 13,4 => 13,2 g/dl | HT: 39,9 => 40,4 %", ...],
    "terapias": [...], "exame_fisico": [...], "evolucao": [...],
    "impressao": [...], "conduta": [...],
    "avisos": ["texto que vai para o rodapé, nunca para o bloco"]
  }
"""

import argparse
import copy
import datetime as dt
import json
import re
import sys

from plantao_ao_vivo.motor import bic, checagens
from plantao_ao_vivo.motor import peso as PESO

# ── Dicionário canônico de balanço hídrico ──────────────────────────────────
# Radical curto (<= 3 letras) só casa com PALAVRA INTEIRA ("ev", "sf", "ch", "uf"),
# para "ev" não engolir "evacuação". Vence o radical mais longo que casar.
CANON = {
    # GANHOS
    "dieta": "ganho", "nutren": "ganho", "diamax": "ganho", "proline": "ganho",
    "nutri": "ganho", "tne": "ganho", "npt": "ganho", "enteral": "ganho",
    "parenteral": "ganho", "agua": "ganho", "água": "ganho", "hidrat": "ganho",
    "soro": "ganho", "sf": "ganho", "sg": "ganho", "ringer": "ganho",
    "ev": "ganho", "endovenoso": "ganho", "bomba": "ganho", "bic": "ganho",
    "dil": "ganho", "diluic": "ganho", "diluiç": "ganho", "medicac": "ganho",
    "medicaç": "ganho", "hemocomp": "ganho", "ch": "ganho", "plasma": "ganho",
    "albumina": "ganho", "ingesta": "ganho", "vo": "ganho", "reposic": "ganho",
    "reposiç": "ganho", "infus": "ganho", "sedac": "ganho", "sedaç": "ganho",
    "noradren": "ganho", "nora": "ganho", "propofol": "ganho", "fentanil": "ganho",
    "fenta": "ganho", "precedex": "ganho", "midazol": "ganho",
    "hemac": "ganho", "hemác": "ganho", "plaquet": "ganho", "crioprec": "ganho", "adrenal": "ganho",
    "vasopress": "ganho", "dobuta": "ganho", "dexmedet": "ganho", "bicarb": "ganho", "glicose": "ganho",
    "atb": "ganho", "antibiot": "ganho",
    # PERDAS
    "diurese": "perda", "diur": "perda", "urin": "perda", "svd": "perda", "sog": "perda",
    "sng": "perda", "gastric": "perda", "residuo": "perda", "resíduo": "perda",
    "dreno": "perda", "penrose": "perda", "torax": "perda", "tórax": "perda",
    "evacuac": "perda", "evacuaç": "perda", "fezes": "perda", "fistula": "perda",
    "fístula": "perda", "vomito": "perda", "vômito": "perda", "emese": "perda",
    "aspirado": "perda", "sangramento": "perda", "uf": "perda", "drenag": "perda", "hemovac": "perda",
    "colostom": "perda", "ileostom": "perda", "cvvhdf": "perda", "hemodiafil": "perda",
    "ultrafiltr": "perda", "hemodial": "perda", "dialise": "perda", "diálise": "perda",
}

# Limiares (BRIEFING §2). Dx < 70 e TAX > 37,8 foram acrescentados em 11/10/2026
# para hipoglicemia e febre não passarem calados — ver docs/DECISOES.md.
LIMIARES = {
    "PAS": [("lt", 90, "< 90")],
    "PAD": [("lt", 50, "< 50")],
    "PAM": [("lt", 65, "< 65")],
    "FC": [("gt", 100, "> 100")],
    "FR": [("gt", 20, "> 20")],
    "SpO2": [("lt", 92, "< 92")],
    "TAX": [("lt", 35.5, "< 35,5"), ("gt", 37.8, "> 37,8")],
    "Dx": [("gt", 180, "> 180"), ("lt", 70, "< 70")],
}
UNID = {"PAS": "mmHg", "PAD": "mmHg", "PAM": "mmHg", "FC": "bpm", "FR": "rpm",
        "SpO2": "%", "TAX": "ºC", "Dx": "mg/dl"}
ORDEM_VITAIS = ["PAS", "PAD", "PAM", "FC", "FR", "SpO2", "TAX", "Dx"]

TITULOS = {
    "vitais": "Sinais vitais + balanço",
    "laboratorio": "Laboratório:",
    "terapias": "Terapias vigentes:",
    "exame_fisico": "Exame físico:",
    "evolucao": "Evolução / Eventos 24 h:",
    "impressao": "Impressão / Problemas ativos:",
    "conduta": "Plano terapêutico e Condutas:",
}


# ── utilidades ───────────────────────────────────────────────────────────────
def _fmt(n, casas=None):
    """Inteiro sem casa; decimal com vírgula BR; milhar com ponto."""
    if n is None:
        return "?"
    n = float(n)
    if casas is not None:
        return f"{n:.{casas}f}".replace(".", ",")
    if n.is_integer():
        return f"{int(n):,}".replace(",", ".")
    inteiro, dec = f"{n:.1f}".split(".")
    return f"{int(inteiro):,}".replace(",", ".") + "," + dec


# ── horários da folha (Mod. 0120-01): aferição q2h, 07 h a 05 h ─────────────
SLOTS = ("07", "09", "11", "13", "15", "17", "19", "21", "23", "01", "03", "05")
DIURNO, NOTURNO = set(SLOTS[:6]), set(SLOTS[6:])
HORA = re.compile(r"^(\d{1,2})(?:\s*h(?:\s*\d{2})?|:\d{2})?$")  # "7", "07", "7h", "7h30", "07:30"; 24 = 00
AGREGADO = {"max", "min", "flag"}


def _hora(k):
    m = HORA.match(str(k).strip())
    return f"{int(m.group(1)) % 24:02d}" if m and int(m.group(1)) <= 24 else None


def _valores(dados):
    """Valores de uma série em dict que NÃO é por hora nem agregado (chave inválida): os valores, nunca as chaves."""
    out = []
    for v in dados.values():
        out += v if isinstance(v, list) else [v]
    return out


def chaves_fora_de_hora(dados):
    """Chaves de uma série em dict que não são hora da folha (o agregado max/min/flag não conta)."""
    if not isinstance(dados, dict) or set(dados) <= AGREGADO:
        return []
    return [k for k in dados if not _hora(k)]


def por_hora(dados):
    """{'07': 146, '09': [120, 118], …} -> (horas, valores em ordem). Outra coisa -> None."""
    if not isinstance(dados, dict) or not dados or not all(_hora(k) for k in dados):
        return None
    horas, valores = [], []
    for k, v in dados.items():
        horas.append(_hora(k))
        valores += v if isinstance(v, list) else [v]
    return horas, valores


def _num(v, ml=False):
    """Converte célula em (valor_numérico, texto_exibido). '?' -> (None, '?'). ml=True: "1.450" é mil e quatrocentos."""
    if v is None:
        return None, None
    if isinstance(v, bool):
        return None, "?"
    if isinstance(v, (int, float)):
        return float(v), None
    s = str(v).strip().replace(" ", "")
    if ml and re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "")
    s = s.replace(",", ".")
    m = re.fullmatch(r"([<>])\s*(\d+(?:\.\d+)?)", s)
    if m:  # "< 20" -> conta como 19,9 para flag; exibe "< 20"
        base = float(m.group(2))
        return (base - 0.1 if m.group(1) == "<" else base + 0.1), f"{m.group(1)} {_fmt(base)}"
    try:
        return float(s), None
    except ValueError:
        return None, "?"


def classify(nome):
    """Categoria canônica de um item de balanço, ou None se desconhecido."""
    s = str(nome).strip().lower()
    palavras = re.findall(r"[a-zà-ú0-9]+", s)
    melhor = None
    for radical, cat in CANON.items():
        if len(radical) <= 3:
            casa = radical in palavras
        else:
            casa = any(p.startswith(radical) for p in palavras) or radical in s
        if casa and (melhor is None or len(radical) > len(melhor[0])):
            melhor = (radical, cat)
    return melhor[1] if melhor else None


# ── balanço ──────────────────────────────────────────────────────────────────
def calc_balanco(ganhos, perdas):
    avisos, it_g, it_p = [], [], []
    g_total = p_total = 0.0

    def consumir(itens, lado):
        nonlocal g_total, p_total
        for it in itens or []:
            nome = it.get("nome", "?")
            if it.get("serie") is not None:
                serie = it["serie"]
                ph = por_hora(serie)
                if isinstance(serie, dict) and not ph:
                    avisos.append(f"'{nome}': série com chave que não é hora ({', '.join(map(str, chaves_fora_de_hora(serie)))})"
                                  " — somados os valores, conferir")
                    serie = _valores(serie)
                elif not isinstance(serie, (dict, list)):
                    avisos.append(f"'{nome}': série em formato inválido ({str(serie)[:30]}) — NÃO somado")
                    continue
                vals = [_num(v, ml=True) for v in (ph[1] if ph else serie)]
                ileg = sum(1 for v, t in vals if v is None and t == "?")
                ml = sum(v for v, _ in vals if v is not None)
                if ileg:
                    avisos.append(f"'{nome}': {ileg} célula(s) ilegível(is) — soma pode estar subestimada")
            else:
                ml, _ = _num(it.get("ml"), ml=True)
                if ml is None:
                    avisos.append(f"'{nome}' sem volume legível — fora da conta")
                    continue
            cat = classify(nome)
            if cat is None:
                avisos.append(f"'{nome}' fora do dicionário — NÃO somado")
                continue
            if cat != lado:
                avisos.append(f"RECLASSIFICADO: '{nome}' veio como {lado}, é {cat} — corrigido")
            if cat == "ganho":
                g_total += ml; it_g.append((nome, ml))
            else:
                p_total += ml; it_p.append((nome, ml))

    consumir(ganhos, "ganho")
    consumir(perdas, "perda")
    return {"ganho_total": g_total, "perda_total": p_total, "balanco": g_total - p_total,
            "itens_ganho": it_g, "itens_perda": it_p, "avisos": avisos}


# ── sinais vitais ────────────────────────────────────────────────────────────
def resumo_vital(nome, dados):
    """
    dados: lista horária (números, '?', '< 20')  OU
           {"max":..,"min":.., "flag": N | {"< 50": N}}  quando só se tem o agregado.
    Retorna (texto_max, texto_min, flags[], avisos[], lista_dx_ordenada|None)
    """
    avisos, flags = [], []
    lim = LIMIARES.get(nome, [])
    ph = por_hora(dados)
    horas_ileg = ""
    if isinstance(dados, dict) and not ph and chaves_fora_de_hora(dados):
        avisos.append(f"{nome}: série com chave que não é hora ({', '.join(map(str, chaves_fora_de_hora(dados)))}) "
                      "— conferir")
        dados = _valores(dados)
    elif not isinstance(dados, (dict, list)):
        avisos.append(f"{nome}: formato inválido ({str(dados)[:30]}) — fora do bloco")
        return "?", "?", [], avisos, None
    if ph:
        horas_ileg = ", ".join(f"{_hora(k)} h" for k, v in dados.items()
                               if any(_num(x) == (None, "?") for x in (v if isinstance(v, list) else [v])))
        dados = ph[1]
    if isinstance(dados, dict):
        vmax, tmax = _num(dados.get("max"))
        vmin, tmin = _num(dados.get("min"))
        if "?" in (tmax, tmin):
            avisos.append(f"{nome}: máximo ou mínimo ilegível no agregado")
        # limiares que o próprio máx/mín cruzam: dizem a qual limiar um "flag": N se refere
        cruzados = [label for comp, ref, label in lim
                    if (comp == "lt" and vmin is not None and vmin < ref) or (comp == "gt" and vmax is not None
                                                                              and vmax > ref)]
        fl = dados.get("flag")
        if isinstance(fl, int) and not isinstance(fl, bool) and fl and lim:
            rot = cruzados[0] if len(cruzados) == 1 else (lim[0][2] if len(lim) == 1 else None)
            if rot:
                flags.append(f"[{fl}x {rot}]")
            else:
                avisos.append(f"{nome}: flag {fl}x sem saber o limiar ({' ou '.join(l[2] for l in lim)}): fora do "
                              "bloco, conferir")
            if not cruzados and None not in (vmax, vmin):
                avisos.append(f"{nome}: flag {fl}x, mas o máx/mín não passa do limiar: conferir")
        elif isinstance(fl, dict):
            flags += [f"[{n}x {k}]" for k, n in fl.items() if n]
        for label in cruzados:
            if not any(label in f for f in flags):
                avisos.append(f"{nome}: o agregado passa do limiar {label} sem a contagem: conferir quantas vezes")
        return tmax or _fmt_v(nome, vmax), tmin or _fmt_v(nome, vmin), flags, avisos, None
    pares = [_num(v) for v in dados]
    ileg = sum(1 for v, t in pares if v is None and t == "?")
    if ileg:
        avisos.append(f"{nome}: {ileg} aferição(ões) ilegível(is) fora do Máx - Mín"
                      + (f" ({horas_ileg})" if horas_ileg else ""))
    validos = [(v, t) for v, t in pares if v is not None]
    if not validos:
        return "?", "?", [], avisos, None
    for comp, ref, label in lim:
        hits = sum(1 for v, _ in validos if (v < ref if comp == "lt" else v > ref))
        if hits:
            flags.append(f"[{hits}x {label}]")
    vmax = max(validos, key=lambda x: x[0])
    vmin = min(validos, key=lambda x: x[0])
    dx = None
    if nome == "Dx":
        dx = [t or _fmt_v(nome, v) for v, t in sorted(validos, key=lambda x: -x[0])]
    return vmax[1] or _fmt_v(nome, vmax[0]), vmin[1] or _fmt_v(nome, vmin[0]), flags, avisos, dx


def contagem_vital(nome, dados):
    """Os números do `resumo_vital`, em número (para quem guarda em tabela, como o SASI):
    {"max", "min", "n": aferições legíveis, "ilegiveis", "fora": [(comparador, limiar, vezes), …]}, com um item em
    `fora` por limiar do vital, na ordem do LIMIARES. Só de série com as aferições (lista ou por hora): do agregado
    {"max", "min"} não se sabe quantas foram, e a resposta é None. Máximo ou mínimo que na folha é "< 20" ou "> 500"
    fica None: não há o número."""
    ph = por_hora(dados)
    valores = ph[1] if ph else dados if isinstance(dados, list) else None
    if valores is None:
        return None
    pares = [_num(v) for v in valores]
    validos = [(v, t) for v, t in pares if v is not None]
    if not validos:
        return None
    vmax, vmin = max(validos, key=lambda x: x[0]), min(validos, key=lambda x: x[0])
    return {"max": None if vmax[1] else vmax[0], "min": None if vmin[1] else vmin[0], "n": len(validos),
            "ilegiveis": sum(1 for v, t in pares if v is None and t == "?"),
            "fora": [(comp, ref, sum(1 for v, _ in validos if (v < ref if comp == "lt" else v > ref)))
                     for comp, ref, _ in LIMIARES.get(nome, [])]}


def _fmt_v(nome, v):
    if v is None:
        return "?"
    return _fmt(v, 1) if nome == "TAX" else _fmt(round(v) if nome != "TAX" else v)


def _eh_vm(sup):
    return bool(sup) and bool(re.search(r"\bVM\b|ventila|TQT.*(PCV|VCV|PSV)|IOT", sup, re.I))


def _sup_linha_propria(sup):
    """'Sup O2:' em linha própria depois do Dx: VM e também VNI/BiPAP/CPAP (05/12/2026: "TQT em BiPAP" e "CNAF ·
    VNI" entre parênteses no fim do SpO2 deixavam a linha ilegível). AA, cateter, máscara e CNAF sozinho continuam
    entre parênteses. O peso predito e o VC alvo seguem só para VM (`_eh_vm`)."""
    return _eh_vm(sup) or (bool(sup) and bool(re.search(r"\b(VNI|BiPAP|CPAP)\b", sup, re.I)))


# ── texto do laboratório e do exame físico (05/12/2026: "melhore a formatação … qualidade do texto") ─────────────
# Gaso: só os 7 da linha Gaso do BRIEFING, nesta ordem. O resto que o gasômetro imprime (Na, K, Hb, Hct, Glu, P/F…)
# sai da linha mesmo que a extração o tenha copiado.
_GASO = (("pH", r"ph"), ("pCO2", r"pco2"), ("pO2", r"po2"), ("HCO3", r"hco3-?"), ("BE", r"be(-?ecf)?"),
         ("SatO2", r"sato2|so2%?|sat"), ("Lactato", r"lactato|lac"))
# Decimais: "9,70" => "9,7", "137,0" => "137"; CR, K e MG guardam uma casa ("1,0").
_LAB_PADRAO = re.compile(r"^(HB|HT|PLAQ|LEUCO|UR|CR|NA|K|MG|CAI|P)\s*:", re.I)
_UMA_CASA = {"CR", "K", "MG"}


def _gaso_limpa(linha):
    # o rótulo fica como veio, com a data e a hora da coleta: "Gaso (05/12 00:34):", "Gaso A (05/12 00:34):"
    m = re.match(r"^(Gaso\b[^:(]*(?:\([^)]*\))?\s*:)\s*(.*)$", linha)
    if not m:
        return linha
    achados = {}
    for item in re.split(r"\s+[/|]\s+", m.group(2).strip()):
        km = re.match(r"^(\S+)\s+(.+)$", item.strip())
        if not km:
            continue
        chave = checagens._sem_acento(km.group(1)).replace(" ", "")
        for nome, padrao in _GASO:
            if nome not in achados and re.fullmatch(padrao, chave):
                achados[nome] = km.group(2).strip()
                break
    if not achados:
        return linha
    return m.group(1) + " " + " / ".join(f"{n} {achados[n]}" for n, _ in _GASO if n in achados)


def _sem_zeros(rotulo, txt):
    def curto(m):
        dec = m.group(2).rstrip("0")
        if dec:
            return f"{m.group(1)},{dec}"
        return f"{m.group(1)},0" if rotulo in _UMA_CASA else m.group(1)
    return re.sub(r"\b(\d+),(\d+)\b", curto, txt)


def lab_limpo(linha):
    """Linha do bloco Laboratório como a evolução imprime: Gaso com os 7 itens; HB/LEUCO/UR sem zero à direita."""
    linha = re.sub(r"\s+", " ", str(linha)).strip()
    if linha.lower().startswith("gaso"):
        return _gaso_limpa(linha)
    if not _LAB_PADRAO.match(linha):
        return linha
    partes = []
    for seg in linha.split(" | "):
        m = re.match(r"^([A-Za-z0-9]+)(\s*:\s*)(.*)$", seg)
        partes.append(m.group(1) + m.group(2) + _sem_zeros(m.group(1).upper(), m.group(3)) if m else seg)
    return " | ".join(partes)


# Exame físico copiado da evolução anterior: rótulos como ele escreveu (são os do prontuário daquele paciente); o
# motor só tira tab e espaço duplo, acerta o " // " entre achados e fecha com ponto.
def exame_limpo(linha):
    linha = re.sub(r"\s+", " ", str(linha)).strip()
    if not linha:
        return linha
    m = re.match(r"^(-\s*)?([^:]{1,40}):\s*(.*)$", linha)
    pre, rot, corpo = (m.group(1) or "", m.group(2).strip() + ": ", m.group(3)) if m else ("", "", linha)
    corpo = re.sub(r"\s*//\s*", " // ", corpo).strip()
    if corpo and corpo[-1] not in ".;:!":
        corpo += "."
    return (pre + rot + corpo).rstrip()


def _partes_fora_de_parenteses(txt, sep=";"):
    partes, nivel, atual = [], 0, ""
    for c in txt:
        nivel += (c == "(") - (c == ")")
        if c == sep and nivel == 0:
            partes.append(atual)
            atual = ""
        else:
            atual += c
    return [p.strip() for p in partes + [atual] if p.strip()]


def conduta_limpa(linhas):
    """Plano como o BRIEFING manda (05/12/2026, "quebra de linhas"): item com uma ordem fica na linha do tema; com
    duas ou mais ("2. Tema: a; b."), cada ordem vai para o seu "- ". Profilaxias ficam numa linha só."""
    out = []
    for l in (re.sub(r"\s+", " ", str(x)).strip() for x in linhas):
        if l.startswith("- "):  # um "- " com duas ordens vira dois
            partes = _partes_fora_de_parenteses(l[2:])
            if len(partes) < 2:
                out.append(l)
                continue
            fim = "." if l.endswith(".") else ";"
            for i, p in enumerate(partes):
                p = p.rstrip(".;")
                out.append(f"- {p[:1].upper()}{p[1:]}{fim if i == len(partes) - 1 else ';'}")
            continue
        m = re.match(r"^(\d+\.\s[^:]{1,40}:)\s*(.+)$", l)
        partes = _partes_fora_de_parenteses(m.group(2)) if m else []
        if not m or len(partes) < 2 or re.match(r"^\d+\.\s*Profilaxia", l, re.I):
            out.append(l)
            continue
        out.append(m.group(1))
        for i, p in enumerate(partes):
            p = p.rstrip(".;")
            out.append(f"- {p[:1].upper()}{p[1:]}{'.' if i == len(partes) - 1 else ';'}")
    return out


# ── peso: o que depende dele (peso.py e bic.py fazem a conta; aqui só o texto) ───────────────────────────────────
def _calc_peso(leito, meta, vm):
    """Linha 'Peso: …' do bloco e os dados para a ficha. Sem peso -> (None, {}, [])."""
    p = PESO.ler(leito)
    if not p:
        return None, {}, []
    avisos = []
    idade, sexo = PESO.idade_sexo(leito.get("idade_sexo"))
    dados = {"peso": p, "idade": idade, "sexo": sexo, "pp": None, "vc": None}
    partes = [f"Peso: {_fmt(p['kg'])} kg"]
    if not sexo:
        avisos.append("`idade_sexo` fora do formato \"90F\": peso predito e ClCr não calculados")
    if p["altura_cm"]:
        partes.append(f"Altura: {_fmt(p['altura_cm'])} cm")
        if sexo:
            dados["pp"] = PESO.peso_predito(sexo, p["altura_cm"])
            if vm:
                dados["vc"] = PESO.vc(dados["pp"])
                partes.append(f"Peso predito: {_fmt(round(dados['pp']))} kg "
                              f"(VC 6 - 8 ml/kg: {dados['vc'][0]} - {dados['vc'][1]} ml)")
    elif vm:
        avisos.append("em VM sem `altura_cm` no `peso`: peso predito e VC alvo (6 - 8 ml/kg) não calculados")
    n = PESO.dias(p, _data(meta.get("data")))
    if n is not None and n > 30:
        avisos.append(f"peso de {p['data']} (há {n} dias): confirmar se ainda vale")
    return " | ".join(partes), dados, avisos


DIURESE = re.compile(r"diur|urin|svd", re.I)
TRS = re.compile(r"\buf\b|cvvh|dialis|hemodi")  # sobre o texto sem acento e minúsculo


def _em_trs(leito):
    """Em TRS (UF, CVVHDF, diálise no balanço, ou linha TRS na ficha)? Aí ClCr e KDIGO pelo débito não valem."""
    perdas = [checagens._sem_acento(it.get("nome", "")) for it in leito.get("perdas") or [] if isinstance(it, dict)]
    linhas = [x for x in (leito.get("ficha") or {}).get("infusoes") or [] if isinstance(x, (list, tuple)) and x]
    return any(TRS.search(n) for n in perdas) or any(str(x[0]).strip().upper() == "TRS" for x in linhas)


def _diurese_ilegivel(leito):
    """Alguma célula de diurese ilegível? (a soma sai subestimada e o débito daria KDIGO falso)."""
    for it in leito.get("perdas") or []:
        if not (isinstance(it, dict) and DIURESE.search(str(it.get("nome", "")))):
            continue
        serie = it.get("serie")
        if serie is None:
            celulas = [it.get("ml")]
        else:
            ph = por_hora(serie)
            celulas = ph[1] if ph else (_valores(serie) if isinstance(serie, dict) else serie)
        if any(_num(v, ml=True) == (None, "?") for v in (celulas if isinstance(celulas, list) else [celulas])):
            return True
    return False


def horas_do_balanco(leito, meta, jan):
    """Quantas horas o balanço cobre: `horas_balanco`, 24 na janela de 24 h ou, no balanço parcial, as horas que as
    células cobrem (28/11/2026). None = não dá para saber (ou está fora de 1 a 24 h)."""
    horas = leito.get("horas_balanco", meta.get("horas_balanco"))
    if horas is None and janela_do_balanco(leito, meta, jan) == "24 h":
        horas = 24
    elif horas is None:
        horas = (cobertura(leito) or {}).get("bal_horas")
    h, _ = _num(horas) if horas is not None else (None, None)
    return h if h and 1 <= h <= 24 else None


def _calc_debito(diurese_ml, dados, leito, meta, jan, trs=False):
    """Linha 'Débito urinário: … ml/kg/h em N h [KDIGO n pelo débito]'. Horas: `horas_balanco` ou a janela de 24 h.
    O estágio sai do número mostrado (2 casas), para não sair "0,50 [KDIGO 2]". Em TRS, só o débito (TRS já é 3)."""
    h = horas_do_balanco(leito, meta, jan)
    if not h:
        return None, None, [f"débito urinário em ml/kg/h não calculado: janela \"{jan}\" sem `horas_balanco` "
                            "(quantas horas o balanço cobre)"]
    if _diurese_ilegivel(leito):
        return None, None, ["débito urinário em ml/kg/h não calculado: diurese com célula ilegível (a soma sairia "
                            "subestimada)"]
    if diurese_ml <= 0:
        return None, None, ["diurese 0 ml: confirmar se é anúria (SVD) ou diurese não quantificada (fralda); "
                            "KDIGO pelo débito não calculado"]
    ml_kg_h = bic.arred(PESO.debito(diurese_ml, h, dados["peso"]["kg"]), 2)
    kd = None if trs else PESO.kdigo_debito(ml_kg_h, h)
    deb = {"ml_kg_h": _fmt(ml_kg_h, 2), "horas": _fmt(h), "kdigo": kd}  # 2 casas fixas: "0,50", não "0,5"
    linha = f"Débito urinário: {deb['ml_kg_h']} ml/kg/h em {deb['horas']} h" + (f" [KDIGO {kd} pelo débito]" if kd else "")
    return linha, deb, []


def _calc_infusoes(leito, dados):
    """Drogas de `infusoes_continuas` com dose (bic.py), na ordem DVA, SEDAÇÃO, BNM. Devolve (itens, avisos)."""
    kg = dados.get("peso", {}).get("kg") if dados else None
    itens, avisos = [], []
    for item in leito.get("infusoes_continuas") or []:
        if not isinstance(item, dict):
            avisos.append("`infusoes_continuas`: item fora do formato {\"droga\", \"ampolas\", …}")
            continue
        r = bic.linha(item, kg, leito.get("ganhos"))
        if r is None:
            avisos.append(f"`infusoes_continuas`: \"{item.get('droga')}\" fora da tabela das calculadoras: dose não "
                          "calculada (deixe a droga na linha manual da ficha)")
            continue
        avisos += r["avisos"]
        if r["evolucao"]:
            itens.append(r)
    itens.sort(key=lambda r: bic.GRUPOS.index(r["grupo"]))
    return itens, avisos


def _calc_clcr(lab, dados, trs=False):
    """Linha 'CLCR (Cockcroft-Gault): N ml/min' a partir do CR do laboratório. Devolve (linha, valor, avisos)."""
    cr, anterior = PESO.creatinina(lab)
    if not (dados.get("peso") and dados.get("idade") and dados.get("sexo") and cr):
        return None, None, []
    if trs:
        return None, None, ["em TRS: ClCr por Cockcroft-Gault não calculado (não serve para ajustar dose; vale a "
                            "modalidade de TRS)"]
    p = dados["peso"]
    valor = round(PESO.clcr(dados["idade"], dados["sexo"], p["kg"], cr))
    avisos = []
    if anterior and cr > anterior:
        avisos.append(f"ClCr por Cockcroft-Gault com creatinina em ascensão ({_fmt(anterior)} => {_fmt(cr)}): "
                      "superestima a função renal")
    if p["altura_cm"] and PESO.imc(p["kg"], p["altura_cm"]) >= 30:
        avisos.append(f"IMC {round(PESO.imc(p['kg'], p['altura_cm']))}: o ClCr por Cockcroft-Gault com o peso real "
                      "superestima a função renal (considerar o peso ajustado)")
    return f"CLCR (Cockcroft-Gault): {valor} ml/min", valor, avisos


# ── montagem por leito (estrutura usada pelo texto E pelo gerador .docx) ────
def compute_leito(leito, meta=None):
    meta = meta or {}
    if evolucao_noturna(leito, meta):  # 07 - 19 h; o preparar já cortou, aqui é para quem chama direto
        leito = copy.deepcopy(leito)
        recorta_dia(leito)
    avisos = list(leito.get("avisos", []))
    nome = leito.get("nome") or leito.get("iniciais", "?")
    ini = leito.get("iniciais")
    cab = f"LEITO {leito.get('leito', '?')} — {nome}" + (f" ({ini})" if ini and ini != nome else "")
    if leito.get("dia_internacao") or leito.get("dia_uti"):
        cab += f" — {leito.get('dia_uti') or 'DH ' + leito['dia_internacao']}"
    data, turno = meta.get("data", ""), leito.get("turno") or meta.get("turno", "")
    if data or turno:
        cab += f" — {data} {turno}".rstrip()

    vitais = leito.get("vitais", {})
    jan, av_jan = janela_efetiva(leito, meta)
    jan_bal = janela_do_balanco(leito, meta, jan)
    avisos += av_jan
    linhas = []
    sup = leito.get("sup_o2")
    vm = _eh_vm(sup)
    propria = _sup_linha_propria(sup)
    for nm in ORDEM_VITAIS:
        if nm not in vitais:
            continue
        tmax, tmin, flags, av, dx = resumo_vital(nm, vitais[nm])
        avisos += av
        if nm == "Dx":
            val = " / ".join(dx) if dx else f"{tmax} / {tmin}"
        else:
            val = f"{tmax} - {tmin}"
        linha = f"{nm}: {val} {UNID[nm]}"
        if nm == "SpO2" and sup and not propria:
            linha += f" ({sup})"
        if flags:
            linha += " " + " ".join(flags)
        linhas.append(linha)
        if nm == "Dx" and sup and propria:
            linhas.append(f"Sup O2: {sup}")
    if sup and propria and "Dx" not in vitais:
        linhas.append(f"Sup O2: {sup}")
    calculadas = []  # linhas que o motor escreveu a partir do peso e das bombas (a ficha não as lê como célula)
    l_peso, dados, av = _calc_peso(leito, meta, vm)
    avisos += av
    if l_peso:
        linhas.append(l_peso); calculadas.append(l_peso)

    bal = calc_balanco(leito.get("ganhos"), leito.get("perdas"))
    avisos += bal["avisos"]
    conf = leito.get("conferencia_enfermagem") or {}
    diur = sum(ml for n, ml in bal["itens_perda"] if re.search(r"diur|urin|svd", n, re.I))
    for rot, calc, inf in (("Ganhos", bal["ganho_total"], conf.get("ganhos")),
                           ("Perdas", bal["perda_total"], conf.get("perdas")),
                           ("Diurese", diur, conf.get("diurese")),
                           ("BH", bal["balanco"], conf.get("bh"))):
        if inf is None:
            continue
        v_inf, _ = _num(inf, ml=True)
        if v_inf is None:
            avisos.append(f"CONFERÊNCIA — {rot}: rodapé ilegível (\"{inf}\"), não conferido")
        elif abs(calc - v_inf) > 0.5:
            avisos.append(f"CONFERÊNCIA — {rot}: folha diz {_fmt(v_inf)}, células somam {_fmt(calc)}")
    tem_bal = bool(leito.get("ganhos") or leito.get("perdas"))
    dieta = leito.get("dieta")
    if dieta:  # 02/11/2026: sem "Ingesta hídrica" no bloco (os ganhos vão só para a ficha-cola)
        linhas.append(f"Dieta: {dieta}")
    evac_ml = sum(ml for n, ml in bal["itens_perda"] if re.search(r"evacua|fezes", n, re.I))
    if leito.get("evacuacao") or evac_ml:
        txt = leito.get("evacuacao") or ""
        if evac_ml:
            txt = (txt + ", " if txt else "") + f"{_fmt(evac_ml)} ml"
        linhas.append(f"Evacuação: {txt}")
    outras = [(n[:1].upper() + n[1:], ml) for n, ml in bal["itens_perda"]
              if not re.search(r"diur|urin|svd|evacua|fezes", n, re.I)]
    debito, trs = None, _em_trs(leito)
    if any(DIURESE.search(n) for n, _ in bal["itens_perda"]):
        linhas.append(f"Diurese: {_fmt(diur)} ml")
        if dados:
            l_deb, debito, av = _calc_debito(diur, dados, leito, meta, jan, trs)
            avisos += av
            if l_deb:
                linhas.append(l_deb); calculadas.append(l_deb)
    for n, ml in outras:
        linhas.append(f"{n}: {_fmt(ml)} ml")
    infusoes, av = _calc_infusoes(leito, dados)
    avisos += av
    for it in infusoes:
        linhas.append(it["evolucao"]); calculadas.append(it["evolucao"])
    linhas += leito.get("outros_balanco", [])
    if tem_bal:
        b = bal["balanco"]
        linhas.append(f"BH: {'+' if b >= 0 else '-'} {_fmt(abs(b))} ml")

    if tem_bal and not any(nm in (vitais or {}) for nm in ORDEM_VITAIS):
        # 05/12/2026 L02: a página dos sinais vitais não veio e o título dizia "Sinais vitais 24 h" sem vital nenhum
        titulo = f"Balanço {jan_bal}:"
    elif jan_bal == jan:
        titulo = f"{TITULOS['vitais']} {jan}:"
    else:
        titulo = f"Sinais vitais {jan} + balanço {jan_bal}:"
    secoes = [(titulo, linhas)]
    clcr = None
    # 21/11/2026: a evolução sai sem "Terapias vigentes" (a ficha-cola já traz a prescrição). O campo `terapias`
    # continua no JSON: o motor conta os dias de ATB nele e as checagens o leem.
    for chave in ("laboratorio", "exame_fisico", "evolucao", "impressao", "conduta"):
        cont = leito.get(chave)
        if not cont:
            if chave == "evolucao":  # 05/12/2026: as 6 seções sempre; sem fonte, o título fica para ele escrever
                secoes.append((TITULOS[chave], []))
            continue
        if isinstance(cont, str):
            cont = cont.split("\n")
        cont = list(cont)
        if chave == "laboratorio":
            cont = [lab_limpo(c) for c in cont]
        if chave == "exame_fisico":
            cont = [exame_limpo(c) for c in cont]
        if chave == "conduta":
            cont = conduta_limpa(cont)
        if chave == "impressao":
            cont = [c if re.match(r"^\d+\.", c) else f"{i}. {c}" for i, c in enumerate(cont, 1)]
        if chave == "laboratorio" and dados:
            l_clcr, clcr, av = _calc_clcr(cont, dados, trs)
            avisos += av
            if l_clcr:
                cont.append(l_clcr)
        secoes.append((TITULOS[chave], cont))
    avisos = checagens.checar(leito) + avisos  # alergia × prescrição, TEV, duplicidade, suspenso: no topo
    return {"cabecalho": cab, "secoes": secoes, "avisos": avisos, "balanco": bal, "janela": jan,
            "janela_balanco": jan_bal,
            "peso": dados.get("peso"), "pp": dados.get("pp"), "vc": dados.get("vc"), "debito": debito, "clcr": clcr,
            "infusoes": infusoes, "calculadas": calculadas}


def compactar(linhas):
    """Bloco de sinais vitais + balanço como a evolução imprime: um item por linha (29/11/2026: o Dr. desfez à mão a
    linha única de 02/11 nos leitos 02 e 03), com o débito urinário na linha da diurese. O motor guarda as linhas em
    `secoes` (a ficha-cola lê item a item); quem imprime a evolução passa por aqui."""
    out = []
    for l in (l.strip() for l in linhas if l and l.strip()):
        if l.startswith("Débito urinário") and out and out[-1].startswith("Diurese"):
            out[-1] += " | " + l
            continue
        out.append(l)
    return out


def render_leito(leito, meta=None):
    r = compute_leito(leito, meta)
    L = [r["cabecalho"]]
    for i, (titulo, linhas) in enumerate(r["secoes"]):
        L += ["", titulo] + (compactar(linhas) if i == 0 else linhas)
    return "\n".join(L), r["avisos"]


# ── janela: a que a folha cobre de verdade ──────────────────────────────────
# 28/11/2026: folha escaneada às 23 h, preenchida só até 19 - 21 h. O motor chamava de "24 h" (o 19 conta como
# noite) e o débito saía dividido por 24 h. Agora o título é sempre a janela real que as séries cobrem.
def _pos(h):
    """Posição da hora no dia da folha, que começa às 07 h: 07 = 0 … 06 = 23."""
    return (int(h) - 7) % 24


def _hora_da_pos(p):
    return f"{(p + 7) % 24:02d}"


def cobertura(leito):
    """O que a folha cobre, pelas séries por hora. Vitais: aferição às h. Balanço: célula h = de h a h + 1.
    Devolve {"inicio", "fim"} (posições de `_pos`) e, com célula de balanço por hora, {"bal_inicio", "bal_fim",
    "bal_horas"}; sem nenhuma série por hora, None."""
    pv, pb = set(), set()
    for dados in (leito.get("vitais") or {}).values():
        ph = por_hora(dados)
        if ph:
            pv.update(_pos(h) for h in ph[0])
    for it in (leito.get("ganhos") or []) + (leito.get("perdas") or []):
        ph = por_hora(it.get("serie")) if isinstance(it, dict) else None
        if ph:
            pb.update(_pos(h) for h in ph[0])
    if not pv and not pb:
        return None
    fins = ([max(pv)] if pv else []) + ([max(pb) + 1] if pb else [])
    cob = {"inicio": min(pv | pb), "fim": max(fins)}
    if pv:
        cob.update(vit_inicio=min(pv), vit_fim=max(pv))
    if pb:
        cob.update(bal_inicio=min(pb), bal_fim=max(pb) + 1, bal_horas=max(pb) - min(pb) + 1)
    return cob


def _completa(inicio, fim):
    """Cobre o dia da folha: começa às 07 h (ou 08 h, folha de hora par) e chega às 05 h (ou 06 h)."""
    return inicio <= 1 and fim >= 22


# 06/12/2026 (regra dele): a evolução NOTURNA traz sinais vitais e balanço de 07 - 19 h do dia: aferições de 07 a
# 19 h e células de balanço de 07 a 18 h (12 h). A folha chega inteira (fotografada às ~23 h) e o motor corta. Em
# 05/12 a noite saiu "07 - 21 h", "07 - 23 h" e balanço fechado em hora solta, e foi rejeitada. A diurna segue 24 h.
VIT_FIM_DIA, BAL_FIM_DIA = _pos("19"), _pos("18")


def evolucao_noturna(leito, meta):
    """Turno noturno sem recorte pedido (janela 24 h ou nenhuma): vitais e balanço de 07 - 19 h."""
    turno = str(leito.get("turno") or (meta or {}).get("turno") or "").strip().lower()
    pedida = str(leito.get("janela") or (meta or {}).get("janela") or "24 h").strip()
    return (turno == "noturno" and not (leito.get("recorte") or (meta or {}).get("recorte"))
            and bool(re.fullmatch(r"24\s*h(oras)?", pedida, re.I)))


def recorta_dia(leito):
    """Corta a folha em 07 - 19 h, no próprio leito: aferição de 07 a 19 h, célula de balanço de 07 a 18 h. Série
    sem hora (lista, max/min) não dá para cortar: fica e vira aviso. Devolve os avisos."""
    avisos = []
    vit = leito.get("vitais")
    if isinstance(vit, dict):
        for nm, dados in list(vit.items()):
            if por_hora(dados):
                manter = {k: v for k, v in dados.items() if _pos(_hora(k)) <= VIT_FIM_DIA}
                if manter:
                    vit[nm] = manter
                else:
                    del vit[nm]
            elif dados:
                avisos.append(f"{nm} sem hora: não deu para cortar em 07 - 19 h (a série entrou inteira)")
    for lado in ("ganhos", "perdas"):
        itens = leito.get(lado)
        if not isinstance(itens, list):
            continue
        novos = []
        for it in itens:
            if isinstance(it, dict) and por_hora(it.get("serie")):
                manter = {k: v for k, v in it["serie"].items() if _pos(_hora(k)) <= BAL_FIM_DIA}
                if not manter:
                    continue
                it = dict(it, serie=manter)
            elif isinstance(it, dict):
                avisos.append(f"{it.get('nome', lado)} sem célula por hora: não deu para cortar em 07 - 19 h")
            novos.append(it)
        leito[lado] = novos
    return avisos


def _admitido_no_dia(leito, meta):
    data = _data((meta or {}).get("data"))
    adm = _data(leito.get("admissao_uti"), data) if data else None
    return bool(adm and adm == data)


def _janela_dia(leito, meta, horas):
    """Janela da evolução noturna (o preparar já cortou a folha em 07 - 19 h). Folha começando depois das 07 h ou
    acabando antes das 19 h: a janela real, com aviso (a admissão no dia não é aviso)."""
    if not horas:
        return "07 - 19 h", []
    cob = cobertura(leito)
    ini, fim = cob["vit_inicio"], min(cob["vit_fim"], VIT_FIM_DIA)
    real = f"{_hora_da_pos(ini)} - {_hora_da_pos(fim)} h"
    avisos = []
    if ini > 1 and not _admitido_no_dia(leito, meta):  # folha de hora par (08 - 18 h) não é aviso
        avisos.append(f"janela real {real}: a folha do dia começa às {_hora_da_pos(ini)} h")
    if fim < VIT_FIM_DIA - 1:
        avisos.append(f"janela real {real}: a folha do dia termina às {_hora_da_pos(fim)} h")
    return real, avisos


def janela_efetiva(leito, meta):
    """Janela do título. Folha completa (07 a 05 h): "24 h". Folha parcial: a janela real ("07 - 19 h"); se faltou
    o começo (o diurno), ALERTA (erro de 11/10/2026); se só não chegou ao fim (noturno em curso), aviso. Recorte de
    turno pedido (meta.recorte ou leito.janela diferente de 24 h) é respeitado como está. Evolução noturna: 07 - 19 h
    (06/12/2026)."""
    avisos = []
    declarada = leito.get("janela") or meta.get("janela") or "24 h"
    if re.fullmatch(r"24\s*h(oras)?", str(declarada).strip(), re.I):  # "24h", "24 horas": o mesmo pedido
        declarada = "24 h"
    recorte = leito.get("recorte") or meta.get("recorte")
    vitais = leito.get("vitais", {})
    horas = set()
    sem_hora = []
    for nm, dados in vitais.items():
        ph = por_hora(dados)
        if ph:
            horas.update(ph[0])
        elif isinstance(dados, list):
            sem_hora.append(nm)
    if declarada != "24 h" or recorte:
        return declarada, avisos
    if evolucao_noturna(leito, meta):
        jan, av = _janela_dia(leito, meta, horas)
        return jan, avisos + av
    if not horas:
        if sem_hora:
            avisos.append("séries sem hora: o motor não conferiu se a janela de 24 h está completa")
        return declarada, avisos
    cob = cobertura(leito)
    ini, fim = cob["vit_inicio"], cob["vit_fim"]  # a dos vitais; a do balanço sai das células (janela_do_balanco)
    if _completa(ini, fim):
        principais = set()
        for nm in ("PAS", "PAM", "FC"):
            ph = por_hora(vitais.get(nm))
            if ph:
                principais.update(ph[0])
        ref = principais or horas
        faltam = [h for h in SLOTS if h not in ref] if ref & set(SLOTS) else []  # só confere quem segue a folha
        if faltam:
            avisos.append("janela 24 h com aferição faltando às " + ", ".join(f"{h} h" for h in faltam))
        return "24 h", avisos
    real = f"{_hora_da_pos(ini)} - {_hora_da_pos(fim)} h"
    if ini > 1:
        falta = "faltou o diurno" if ini >= 12 else "faltou o começo do diurno"
        avisos.append(f"ALERTA: janela pedida é 24 h, mas só há dados de {_hora_da_pos(ini)} a {_hora_da_pos(fim)} h "
                      f"({falta}): o título saiu {real}")
    else:
        falta = "faltou o noturno" if fim <= 12 else "faltou o fim do noturno"
        avisos.append(f"janela real {real}: a folha não tem dados depois das {_hora_da_pos(fim)} h ({falta})")
    return real, avisos


def janela_do_balanco(leito, meta, jan):
    """Janela do balanço, pelas células por hora: "24 h" se cobrem o dia da folha, senão a real ("07 - 19 h" para
    células de 07 a 18 h). Sem célula por hora, a mesma dos vitais. Recorte pedido é respeitado como está."""
    if leito.get("recorte") or meta.get("recorte") or not re.fullmatch(r"24 h|\d{2} - \d{2} h", jan):
        return jan
    cob = cobertura(leito)
    if not cob or "bal_inicio" not in cob:
        return jan
    if _completa(cob["bal_inicio"], cob["bal_fim"]):
        return "24 h"
    return f"{_hora_da_pos(cob['bal_inicio'])} - {_hora_da_pos(cob['bal_fim'])} h"


# ── dias de ATB e de UTI ─────────────────────────────────────────────────────
ATB_DIA = re.compile(r"\((?:D(\?|\d+),\s*)?I:\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\)")
D_SOLTO = re.compile(r"\(D(\?|\d+)\)")  # "(D3)" sem a data de início: o motor não recalcula, só confere
# campos de texto do leito por onde o D do ATB passa (todos, para a evolução e a ficha não se contradizerem)
TEXTOS_LEITO = ("terapias", "conduta", "evolucao", "impressao")
TEXTOS_FICHA = ("vigiar", "exames")


def _data(txt, ref=None):
    """'01/01/2026' ou '30/12' (ano tirado de ref: a data mais recente que não passa de ref)."""
    m = re.match(r"^\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", str(txt or ""))
    if not m:
        return None
    d, mes, ano = int(m.group(1)), int(m.group(2)), m.group(3)
    if ano:
        ano = int(ano) + (2000 if len(ano) == 2 else 0)
    elif ref:
        ano = ref.year if (mes, d) <= (ref.month, ref.day) else ref.year - 1
    else:
        return None
    try:
        return dt.date(ano, mes, d)
    except ValueError:
        return None


def dias_atb(texto, data, calculados=None):
    """Escreve o D de cada ATB '(D?, I: dd/mm)' pela data do plantão. Devolve (texto, avisos).

    Trecho (entre ";") que diz "suspenso" não é recontado: o D final de um ATB suspenso fica como está.
    Início sem ano que daria mais de 60 dias (ex.: 20/10 num plantão de 19/10 = D364) não é escrito: fica o texto
    e vai para o Conferir. `calculados` (dict) recebe genérico → D, para conferir os "(Dn)" soltos depois."""
    avisos = []
    if not data:
        return texto, avisos

    def troca(m, trecho):
        escrito, d, mes, ano = m.group(1), m.group(2), m.group(3), m.group(4)
        inicio = _data(f"{d}/{mes}" + (f"/{ano}" if ano else ""), data)
        if not inicio or inicio > data:
            avisos.append(f"ATB com início inválido ou depois do plantão: {m.group(0)}")
            return m.group(0)
        n = (data - inicio).days
        if n > 60 and not ano:
            avisos.append(f"ATB com início {d}/{mes} daria D{n} ({m.group(0)}): conferir a data de início")
            return m.group(0)
        if n > 60:
            avisos.append(f"ATB há {n} dias ({m.group(0)}): conferir a data de início")
        if escrito not in (None, "?") and int(escrito) != n:
            avisos.append(f"ATB: estava D{escrito}, a conta dá D{n} (início {d}/{mes} = D0) — corrigido")
        g = checagens.droga_antes(trecho, m.start())
        if calculados is not None and g:
            calculados[g] = n
        return f"(D{n}, I: {d}/{mes}" + (f"/{ano}" if ano else "") + ")"

    def talvez(m):
        # o ATB está suspenso se a ordem de suspender está na mesma oração dele (entre ";", ", " ou ". ")
        antes = re.split(r";|[,.]\s", texto[:m.start()])[-1]
        depois = re.split(r";|[,.]\s", texto[m.end():])[0]
        if checagens.suspenso(antes) or checagens.suspenso(depois):
            return m.group(0)
        return troca(m, texto)
    return ATB_DIA.sub(talvez, texto), avisos


def _dia_uti(leito, data, L):
    """dia_uti pela admissao_uti (admissão = D1). Devolve avisos."""
    adm_txt = leito.get("admissao_uti")
    if not adm_txt:
        return []
    if not data:
        return []  # o aviso de meta.data já saiu
    adm = _data(adm_txt, data)
    if not adm:
        return [f"{L}: admissao_uti ilegível ({adm_txt}): dia de UTI não calculado"]
    n = (data - adm).days + 1
    sem_ano = not re.match(r"^\s*\d{1,2}/\d{1,2}/\d{2,4}", str(adm_txt))
    if adm > data or n > 365 or (sem_ano and n > 180):
        return [f"{L}: admissao_uti {adm_txt} implausível para o plantão (daria D{n}): dia de UTI não mexido, conferir"]
    atual = leito.get("dia_uti") or ""
    if not isinstance(atual, str):
        return []  # o validar acusa o tipo
    m = re.search(r"\bD\s*(\d+)\s*UTI\b", atual, re.I) or re.fullmatch(r"\s*D\s*(\d+)\s*", atual)
    if not atual.strip():
        leito["dia_uti"] = f"D{n} UTI"
        return []
    if not m:
        return [f"{L}: dia_uti fora do formato \"Dn UTI\" (\"{atual}\"): a conta dá D{n} UTI — conferir"]
    avisos = []
    if int(m.group(1)) != n:
        avisos.append(f"{L}: dia de UTI estava D{m.group(1)}, a conta dá D{n} (admissão = D1) — corrigido")
    novo = f"D{n} UTI" if re.search(r"UTI", m.group(0), re.I) else f"D{n}"
    leito["dia_uti"] = atual[:m.start()] + novo + atual[m.end():]
    return avisos


def preparar(payload):
    """Cópia do plantão com os dias calculados (ATB e UTI). Devolve (plantao, avisos por leito 'Lxx: …').

    Campos de texto em string (com quebras de linha) viram lista. Linha de ficha fora do formato
    [rótulo, [itens]] fica como está (o validar acusa)."""
    dados = copy.deepcopy(payload)
    meta = dados.get("meta", {})
    data = _data(meta.get("data"))
    leitos = dados.get("leitos", [dados] if "leito" in dados else [])
    avisos = []
    if meta.get("data") and not (data and re.fullmatch(r"\s*\d{1,2}/\d{1,2}/\d{4}\s*", str(meta["data"]))):
        avisos.append(f"meta.data \"{meta.get('data')}\" fora do formato dd/mm/aaaa: dias de ATB e de UTI não "
                      "calculados")
        data = None
    for leito in leitos:
        L = f"L{leito.get('leito', '?')}"
        if evolucao_noturna(leito, meta):  # 06/12/2026: noite = vitais e balanço de 07 - 19 h; o resto da folha sai
            avisos += [f"{L}: {a}" for a in recorta_dia(leito)]
        avisos += _dia_uti(leito, data, L)
        calculados, textos = {}, []  # textos: (onde, lista, índice) para conferir "(Dn)" e "D?" depois

        def passar(onde, valores, sufixo=""):
            novos = []  # o que não é texto passa como está: o validar acusa o tipo
            for t in valores:
                if isinstance(t, str):
                    t, av = dias_atb(t, data, calculados)
                    avisos.extend(f"{L}: {a}{sufixo}" for a in av)
                    textos.append((onde, t))
                novos.append(t)
            return novos

        for chave in TEXTOS_LEITO + ("plano_anterior", "laboratorio", "exame_fisico", "outros_balanco"):
            if isinstance(leito.get(chave), str):
                leito[chave] = leito[chave].split("\n")
        for chave in TEXTOS_LEITO:
            if isinstance(leito.get(chave), list):
                leito[chave] = passar(chave, leito[chave])
        f = leito.get("ficha") if isinstance(leito.get("ficha"), dict) else {}
        for bloco in ("infusoes", "sistemas"):
            for linha in f.get(bloco) or []:
                if not (isinstance(linha, list) and len(linha) == 2 and isinstance(linha[1], list)):
                    continue
                if str(linha[0]).strip().upper().startswith("SUSPENS"):
                    continue  # ATB suspenso: o D final fica como foi escrito
                linha[1] = passar(f"ficha.{bloco}", linha[1], " (ficha)")
        for bloco in TEXTOS_FICHA:
            if isinstance(f.get(bloco), list):
                f[bloco] = passar(f"ficha.{bloco}", f[bloco], " (ficha)")
        for onde, t in textos:
            for m in D_SOLTO.finditer(t):
                g = checagens.droga_antes(t, m.start())
                if m.group(1) == "?":
                    avisos.append(f"{L}: \"D?\" sem data de início em `{onde}`: {t[:70]}")
                elif g in calculados and int(m.group(1)) != calculados[g]:
                    trecho = t[max(0, m.start() - 30):m.end()].lstrip(" -;,")
                    avisos.append(f"{L}: `{onde}` tem \"…{trecho}\", mas a conta dá D{calculados[g]} para {g}: "
                                  "conferir")
            if re.search(r"\(D\?,", t) and not checagens.suspenso(t):
                avisos.append(f"{L}: \"D?\" não calculado em `{onde}`: {t[:70]}")
    return dados, list(dict.fromkeys(avisos))


def build(payload):
    payload, avisos_dias = preparar(payload)
    if "leitos" in payload:
        meta, leitos = payload.get("meta", {}), payload["leitos"]
    else:
        meta, leitos = {}, [payload]
    out, avisos = [], []
    for leito in leitos:
        txt, av = render_leito(leito, meta)
        out += [txt, ""]
        avisos += [f"L{leito.get('leito', '?')}: {a}" for a in av]
    avisos += avisos_dias
    avisos.sort(key=lambda a: "ALERTA:" not in a)  # alertas de segurança primeiro, ordem mantida
    return "\n".join(out).rstrip() + "\n", avisos


DEMO = {
    "meta": {"unidade": "UTI 4", "data": "27/06/2026", "turno": "diurno", "janela": "24 h"},
    "leitos": [{
        "leito": "01", "nome": "Paciente Demonstração", "iniciais": "PD", "dia_internacao": "5º",
        "sup_o2": "AA", "dieta": "geral hipossódica",
        "vitais": {
            "PAS": [139, 131, 120, 110, 101, 97, 105], "PAD": [84, 80, 72, 66, 61, 49, 63],
            "PAM": {"max": 96, "min": 70}, "FC": [102, 98, 88, 80, 74, 72, 79],
            "FR": [19, 17, 15, 14, 13, 12, 14], "SpO2": [97, 96, 96, "?", 95, 96, 97],
            "TAX": [36.9, 36.4, 36.0, 36.2, 36.1, 36.3, 36.5], "Dx": [116, 165, "< 20"],
        },
        # bug clássico: diurese lançada como ganho; "evacuação" não pode cair em "ev"
        "ganhos": [{"nome": "dieta VO", "serie": [200, 200, 230]}, {"nome": "soro EV", "ml": 400},
                   {"nome": "diurese", "serie": [300, 800]}],
        "perdas": [{"nome": "evacuação", "ml": 100}],
        "conferencia_enfermagem": {"bh": -200},
        "evacuacao": "1x pastosa",
        "laboratorio": ["HB: 9,8 -> 9,5 g/dl | HT: 29 -> 28 %", "CR: 6,4 -> 3,5 mg/dl"],
        "terapias": ["CV: Carvedilol 25 mg VO manhã; AAS 100 mg VO almoço."],
        "exame_fisico": ["Neurológico: ECG 15."],
        "evolucao": ["Sem instabilidade no período."],
        "impressao": ["IC aguda, estável - sem DVA."],
        "conduta": ["1. Cardiovascular:", "- Mantido carvedilol; meta PAM >= 65 mmHg;",
                    "2. Profilaxias: TEV / LAMG / cabeceira 30º."],
    }],
}


def main():
    ap = argparse.ArgumentParser(description="Motor determinístico do plantão UTI.")
    ap.add_argument("--json"); ap.add_argument("--file")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        payload = DEMO
    elif a.json:
        payload = json.loads(a.json)
    elif a.file:
        with open(a.file, encoding="utf-8") as f:
            payload = json.load(f)
    else:
        payload = json.load(sys.stdin)
    txt, avisos = build(payload)
    print(txt)
    if avisos:
        print("---\nRodapé (conferir — fora do bloco):", file=sys.stderr)
        for w in avisos:
            print(f"- {w}", file=sys.stderr)


if __name__ == "__main__":
    main()
