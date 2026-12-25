#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evolucao.py — motor determinístico do plantão (UTI adulto)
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
  - Blocos fixos (cabeçalho, abertura, antecedentes, dispositivos, uso, exames complementares): fixos.py.
  - Cruzamentos de segurança (checagens.py): alergia × prescrição, TEV, duplicidade, droga
    suspensa no plano anterior. Saem como "ALERTA: …" no topo dos avisos.
  - Dias (preparar): ATB escrito "(I: 30/12)" ou "(D?, I: 30/12)" vira "(D2, I: 30/12)" — dia de
    início = D0; dia de UTI sai de `admissao_uti` — dia da admissão = D1 (decisão de 19/10/2026).
    D escrito à mão que diverge da conta é corrigido e vira aviso.

Uso
  python3 gerador/motor/evolucao.py --demo
  python3 gerador/motor/evolucao.py --file plantao.json      # {"meta":{..},"leitos":[..]} ou 1 leito
  python3 gerador/motor/evolucao.py --json '{...}'
  cat plantao.json | python3 gerador/motor/evolucao.py

Entrada (por leito) — ver gerador/schema-plantao.md para o contrato completo
  {
    "leito": "01", "nome": "Fulano de Tal", "idade_sexo": "60M", "dia_uti": "D4 UTI",
    "problemas": [...], "historia": [...], "antecedentes": [...], "muc": [...], "alergia": "nega",
    "dispositivos": [{"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"}, ...],
    "uso": {"dva": [...], ...}, "exames_complementares": [...],
    "vitais": {"PAS": [146, 126, "?", 122], "PAD": {"max": 94, "min": 71, "flag": 0}, ...},
    "sup_o2": "AA" | "VM por TQT, PCV, PEEP 7, FiO2 40 %",
    "dieta": "geral VO",
    "ganhos": [{"nome": "dieta VO", "serie": [200, 200]}, {"nome": "soro EV", "ml": 430}],
    "perdas": [{"nome": "diurese", "serie": [200, 300]}, {"nome": "UF", "ml": 1880}],
    "conferencia_enfermagem": {"ganhos": 1840, "perdas": 1300, "bh": 540},
    "evacuacao": "ausente (última 08/10)",
    "outros_balanco": ["PVC: 8 mmHg"],
    "laboratorio": ["HB: 13,4 => 13,2 g/dl | HT: 39,9 => 40,4 %", ...],
    "terapias": [...], "exame_fisico": [...], "evolucao": [...],
    "impressao": [...], "conduta": [...],
    "avisos": ["texto que vai para o rodapé, nunca para o bloco"]
  }
"""

import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bic  # noqa: E402
import checagens  # noqa: E402
import fixos  # noqa: E402
import peso as PESO  # noqa: E402
from fixos import com_recuo, ler_data  # noqa: E402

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

# Limiares (docs/BRIEFING.md, seção "Limiares"). Dx < 70 e TAX > 37,8 foram acrescentados em 11/10/2026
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
    "dispositivos": "Dispositivos:",
    "uso": "Uso:",
    "exames_complementares": "Exames Complementares:",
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


def ler_hora(k):
    """Hora da folha em dois dígitos: "7h30" -> "07"; "24" -> "00"; o que não é hora -> None."""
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
    return [k for k in dados if not ler_hora(k)]


def por_hora(dados):
    """{'07': 146, '09': [120, 118], …} -> (horas, valores em ordem). Outra coisa -> None."""
    if not isinstance(dados, dict) or not dados or not all(ler_hora(k) for k in dados):
        return None
    horas, valores = [], []
    for k, v in dados.items():
        horas.append(ler_hora(k))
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
        horas_ileg = ", ".join(f"{ler_hora(k)} h" for k, v in dados.items()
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


def _fmt_v(nome, v):
    if v is None:
        return "?"
    return _fmt(v, 1) if nome == "TAX" else _fmt(round(v) if nome != "TAX" else v)


NAO_INVASIVA = re.compile(r"\b(VNI|VMNI|BiPAP|CPAP)\b|n[ãa]o[\s-]+invasiva", re.I)


_AR_AMBIENTE = r"\b(?:ar\s+ambiente|AA)\b"
_ESPONTANEA = r"\b(?:ventila|respira)\w*\s+espont[âa]ne\w*"
_SUPORTE = r"(?:VMI?|[IT]OT|VNI|VMNI|BiPAP|CPAP|CNAF|ventila[çc][ãa]o(?:\s+mec[âa]nica)?|ventilador)\b"
# o suporte que o texto cita e o paciente não usa mais, ou não usa: "saiu de IOT", "sem VNI", "IOT de 28/12 a 30/12"
_FORA_DE_USO = re.compile(
    rf"\b(?:saiu|retirad[oa]|desmamad[oa]|desconectad[oa]|extubad[oa])\s+d[aeo]\s+{_SUPORTE}"
    rf"|\bap[óo]s\s+\d+\s*(?:dias?|d|horas?|h)\s+d[aeo]\s+{_SUPORTE}"
    rf"|\bsem\s+(?:(?:indica[çc][ãa]o|crit[ée]rios?|necessidade)\s+(?:de|para)\s+)?{_SUPORTE}"
    rf"|\b{_SUPORTE}\s+(?:pr[ée]vi[oa]\b|\(?(?:de\s+)?\d\d/\d\d(?:/\d+)?\s*(?:a|at[ée]|-)\s*\d\d/\d\d)", re.I)


# a saída que não aconteceu: "ainda não foi extubado", "sem condições de ser desmamado", "será extubado amanhã"
_NAO_SAIU = re.compile(r"\b(?:n[ãa]o\s+(?:\w+\s+){0,2}|ser[áa]?\s+)$", re.I)
_O2_SEM_TUBO = re.compile(rf"{_AR_AMBIENTE}|\b(?:cateter|m[áa]scara|venturi|macro\w*|VNI|VMNI|BiPAP|CPAP|CNAF)\b", re.I)
_TUBO_DE_VOLTA = re.compile(r"\bre-?[ei]ntub|\bnova\s+(?:IOT|intuba)|\bintubad[oa]\s+novamente|\bfalh"
                            r"|\b(?:voltou|retornou)\s+(?:para|[àa]o?)\s+[IT]OT\b|\b[IT]OT\s+(?:novamente|de\s+novo)\b", re.I)


def _suporte_em_uso(sup):
    """O texto do suporte sem o que já saiu. O tubo citado junto de "extubado" só sai quando o texto traz o suporte
    novo (cateter, máscara, VNI, ar ambiente) e o tubo não voltou; na dúvida, fica VM."""
    sup = sup or ""

    def saiu(m):
        return not _NAO_SAIU.search(m.string[:m.start()])

    sup = _FORA_DE_USO.sub(lambda m: " " if saiu(m) else m.group(0), sup)
    if (any(saiu(m) for m in re.finditer(r"\bextubad", sup, re.I)) and _O2_SEM_TUBO.search(sup)
            and not _TUBO_DE_VOLTA.search(sup)):
        sup = re.sub(r"\b[IT]OT\b", " ", sup, flags=re.I)
    return sup


def _eh_vm(sup):
    """Ventilação mecânica invasiva em uso: pelo nome, pela via (IOT, TOT) ou pela modalidade, que a VNI também usa."""
    sup = re.sub(_ESPONTANEA, " ", _suporte_em_uso(sup), flags=re.I)
    if re.search(r"\b(VMI?|TOT)\b|IOT", sup, re.I):
        return True
    if NAO_INVASIVA.search(sup):
        return False
    return bool(re.search(r"\b(PCV|VCV|PSV|SIMV|APRV|PRVC)\b", sup, re.I)
                or re.search(r"ventila", sup, re.I) and not re.search(_AR_AMBIENTE, sup, re.I))


def _suporte_escrito(sup):
    """"AA" quando o suporte é só ar ambiente, com ou sem "ventilação espontânea"; o resto sai como está no JSON."""
    resto = re.sub(rf"{_AR_AMBIENTE}|{_ESPONTANEA}|\b(?:ventila|respira)\w*|\bem\b|[\s.,;()]", "", sup or "", flags=re.I)
    return "AA" if not resto and re.search(_AR_AMBIENTE, sup or "", re.I) else sup


def _sup_linha_propria(sup):
    """'Sup O2:' em linha própria depois do Dx: VM, VNI, VMNI, BiPAP, CPAP e alto fluxo. AA, cateter e máscara ficam entre
    parênteses no SpO2. O peso predito e o VC alvo seguem só para VM (`_eh_vm`)."""
    em_uso = _suporte_em_uso(sup)
    return _eh_vm(sup) or bool(NAO_INVASIVA.search(em_uso)
                               or re.search(r"\b(CNAF|CAF|HFNC)\b|alto[\s-]*fluxo", em_uso, re.I))


# ── texto do laboratório e do exame físico (05/12/2026: "melhore a formatação … qualidade do texto") ─────────────
# Gaso: só os 7 da linha Gaso do BRIEFING, nesta ordem. O resto que o gasômetro imprime (Na, K, Hb, Hct, Glu, P/F…)
# sai da linha mesmo que a extração o tenha copiado.
_GASO = (("pH", r"ph"), ("pCO2", r"pco2"), ("pO2", r"po2"), ("HCO3", r"hco3-?"), ("BE", r"be(-?ecf)?"),
         ("SatO2", r"sato2|so2%?|sat"), ("Lactato", r"lactato|lac"))
# Decimais: "9,70" => "9,7", "137,0" => "137"; CR, K e MG guardam uma casa ("1,0").
_LAB_PADRAO = re.compile(r"^(HB|HT|PLAQ|LEUCO|UR|CR|NA|K|MG|CAI|P)\s*:", re.I)
_UMA_CASA = {"CR", "K", "MG"}
_ELETROLITO = re.compile(r"^(NA|K|MG|CAI|P)\s*:", re.I)
# rótulo da gaso: o tipo do laudo ("Gaso A", "Gaso ven.", "Gasometria - venosa"), o que mais vier e a data com a hora da
# coleta. Dois tipos com barra ("Gaso A/V") não são tipo: ficam no "o que mais vier"
_ROTULO_GASO = re.compile(r"(?i)^Gaso(?:metria)?(?:[\s–—-]*(arterial|venos[ao]|art|ven|a|v)\b(?!\.?\s*/)\.?"
                          r"|\b|(?=[av]\s*/))\s*"
                          r"((?:[^:(]|:(?=\d\d\b))*?)\s*(\([^)]*\))?\s*:(?!\d\d\b)\s*(.*)$")
# o tipo em outro ponto do rótulo ("Gaso cateter venoso", "Gaso (venosa 05/12 00:34)"): o pO2 não decide contra ele
_TIPO_NO_ROTULO = re.compile(r"\b(?:(?i:art(?:eria\w*)?|ven(?:os\w*)?)|[AV])\b")
PO2_ARTERIAL = 60  # mmHg: acima disso, a gaso sem o tipo no laudo é arterial


def _gaso_limpa(linha):
    """(linha, aviso ou None): "Gaso arterial (05/12 00:34): pH … / Lactato …", com os 7 itens. A data e a hora da
    coleta ficam sempre no rótulo. O tipo é o do laudo; sem ele, sai do pO2, e a venosa vira aviso. Tipo escrito em
    outro ponto do rótulo: o rótulo fica como veio, com aviso."""
    m = _ROTULO_GASO.match(linha)
    if not m:
        return linha, None
    escrito, resto, coleta, corpo = m.groups()
    achados = {}
    for item in re.split(r"\s+[/|]\s+", corpo.strip()):
        km = re.match(r"^([^\s:=]+)\s*[:=]?\s*(.+)$", item.strip())
        if not km:
            continue
        chave = checagens._sem_acento(km.group(1)).replace(" ", "")
        for nome, padrao in _GASO:
            if nome not in achados and re.fullmatch(padrao, chave):
                achados[nome] = km.group(2).strip()
                break
    tipo, aviso = {"a": "arterial", "v": "venosa"}.get((escrito or "")[:1].lower()), None
    if not tipo:
        onde = " ".join(x for x in ("Gaso", resto, coleta) if x)
        po2 = re.match(r"\d+(?:,\d+)?", achados.get("pO2", ""))
        if _TIPO_NO_ROTULO.search(f"{resto} {coleta or ''}"):
            aviso = f"{onde}: tipo fora do lugar no rótulo, que ficou como veio: conferir se é arterial ou venosa"
        elif not po2:
            aviso = f"{onde}: sem o tipo no laudo e sem pO2 legível: conferir se é arterial ou venosa"
        elif float(po2.group(0).replace(",", ".")) > PO2_ARTERIAL:
            tipo = "arterial"
        else:
            tipo = "venosa"
            aviso = f"{onde}: sem o tipo no laudo, saiu venosa pelo pO2 {po2.group(0)}: conferir"
    if achados:
        corpo = " / ".join(f"{n} {achados[n]}" for n, _ in _GASO if n in achados)
    return " ".join(x for x in ("Gaso", tipo, resto, coleta) if x) + ": " + corpo, aviso


def _sem_zeros(rotulo, txt):
    def curto(m):
        dec = m.group(2).rstrip("0")
        if dec:
            return f"{m.group(1)},{dec}"
        return f"{m.group(1)},0" if rotulo in _UMA_CASA else m.group(1)
    return re.sub(r"\b(\d+),(\d+)\b", curto, txt)


def lab_limpo(linha):
    """Uma linha do Laboratório como a evolução imprime: Gaso com o tipo e os 7 itens; HB/LEUCO/UR sem zero à direita;
    LEUCO com o percentual colado, "(seg 82% / bast 6%)"."""
    linha = re.sub(r"\s+", " ", str(linha)).strip()
    if linha.lower().startswith("gaso"):
        return _gaso_limpa(linha)[0]
    if not _LAB_PADRAO.match(linha):
        return linha
    partes = []
    for seg in linha.split(" | "):
        m = re.match(r"^([A-Za-z0-9]+)(\s*:\s*)(.*)$", seg)
        if m and m.group(1).upper() == "LEUCO":
            seg = re.sub(r"\b((?:seg|bast)\s+[\d,?]+)\s+%", r"\1%", seg)
            m = re.match(r"^([A-Za-z0-9]+)(\s*:\s*)(.*)$", seg)
        partes.append(m.group(1) + m.group(2) + _sem_zeros(m.group(1).upper(), m.group(3)) if m else seg)
    return " | ".join(partes)


def _eletrolito_atual(seg):
    """"NA: 140 => 138" vira "NA: 138"; os outros itens ficam como vieram."""
    if not _ELETROLITO.match(seg):
        return seg
    rotulo, serie = seg.split(":", 1)
    atual = re.split(r"\s*(?:=>|->|→)\s*|(?<=\d)\s*>\s*(?=\d)", serie.strip())[-1]
    return f"{rotulo}: {atual}" if atual else seg


def laboratorio_limpo(linhas):
    """(linhas do Laboratório, avisos). UR e CR ficam numa linha e os eletrólitos na de baixo, só com o valor atual,
    mesmo que venham juntos ou em série."""
    out, avisos = [], []
    for linha in linhas:
        linha = re.sub(r"\s+", " ", str(linha)).strip()
        if linha.lower().startswith("gaso"):
            avisos.append(_gaso_limpa(linha)[1])
        linha = lab_limpo(linha)
        partes = [_eletrolito_atual(p) for p in linha.split(" | ")]
        renais = [p for p in partes if re.match(r"(UR|CR)\s*:", p, re.I)]
        if renais and any(_ELETROLITO.match(p) for p in partes):
            out += [" | ".join(renais), " | ".join(p for p in partes if p not in renais)]
        else:
            out.append(" | ".join(partes))
    return out, [a for a in avisos if a]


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


def _topicos(partes, fim):
    """Uma linha por parte: ordem vira "- Ordem;" e contingência ("=> …") vira subitem, como veio. `fim` fecha a
    última."""
    out = []
    for i, p in enumerate(partes):
        p = p.rstrip(".;") + (fim if i == len(partes) - 1 else ";")
        out.append(com_recuo(p) if p.startswith("=>") else f"- {p[:1].upper()}{p[1:]}")
    return out


def conduta_limpa(linhas):
    """Plano como o BRIEFING manda (05/12/2026, "quebra de linhas"): item com uma ordem fica na linha do tema; com
    duas ou mais ("2. Tema: a; b."), cada ordem vai para o seu "- ". Profilaxias ficam numa linha só. A contingência
    ("=> Se febre: …") é subitem da ordem de cima: em linha própria fica inteira; dentro do item, vai até o ";"."""
    out, profilaxia = [], False
    for l in (re.sub(r"\s+", " ", str(x)).strip() for x in linhas):
        if re.match(r"^\d+\.\s", l):
            profilaxia = bool(re.match(r"^\d+\.\s*Profilaxia", l, re.I))
        if l.startswith("=>"):
            out.append(com_recuo(l))
            continue
        if l.startswith("- ") and profilaxia:  # os "- " das Profilaxias também ficam numa linha só
            out.append(l)
            continue
        if l.startswith("- "):  # um "- " com duas ordens vira dois
            partes = _partes_fora_de_parenteses(l[2:])
            if len(partes) < 2:
                out.append(l)
                continue
            out += _topicos(partes, "." if l.endswith(".") else ";")
            continue
        # com ";" antes dos dois-pontos não é tema, salvo entre parênteses: "3. Resp (VM; PSV): …"
        m = re.match(r"^(\d+\.\s(?:\([^)]*\)|[^:;(]){1,40}:)\s*(.+)$", l)
        partes = _partes_fora_de_parenteses(m.group(2)) if m else []
        if not m or len(partes) < 2 or re.match(r"^\d+\.\s*Profilaxia", l, re.I):
            out.append(l)
            continue
        if all(p.startswith("=>") for p in partes[1:]) and not partes[0].startswith("=>"):  # uma ordem só
            out.append(f"{m.group(1)} {partes[0].rstrip('.;')};")
            out += _topicos(partes[1:], ".")
            continue
        out.append(m.group(1))
        out += _topicos(partes, ".")
    return out


def impressao_numerada(linhas):
    """Cada problema com o seu número; "=>" é subitem do problema de cima e não conta."""
    out, n = [], 0
    for l in linhas:
        if str(l).strip().startswith("=>"):
            out.append(com_recuo(l))
            continue
        n += 1
        out.append(l if re.match(r"^\d+\.", l) else f"{n}. {l}")
    return out


# ── peso: o que depende dele (peso.py e bic.py fazem a conta; aqui só o texto) ───────────────────────────────────
def _calc_peso(leito, vm):
    """(dados do peso para as contas e a ficha-cola, avisos). Sem peso -> ({}, []). A linha "Peso: …" da evolução sai
    nos antecedentes (fixos.py); o peso predito e o VC alvo, só na ficha."""
    kg, altura = PESO.medidas(leito)
    if kg is None:
        return {}, []
    avisos = []
    idade, sexo = PESO.idade_sexo(leito.get("idade_sexo"))
    dados = {"peso": {"kg": kg, "altura_cm": altura}, "idade": idade, "sexo": sexo, "pp": None, "vc": None}
    if not sexo:
        avisos.append("`idade_sexo` fora do formato \"90F\": peso predito e ClCr não calculados")
    if altura and sexo:
        dados["pp"] = PESO.peso_predito(sexo, altura)
        if vm:
            dados["vc"] = PESO.vc(dados["pp"])
    elif vm and not altura:
        avisos.append("em VM sem `altura_cm`: peso predito e VC alvo (6 - 8 ml/kg) não calculados")
    return dados, avisos


def _peso_altura(leito):
    """(peso, altura) do cabeçalho da ficha-cola: "70 kg", "172 cm". O que falta ou não se lê sai "?", cada um por si:
    a altura vale mesmo sem o kg."""
    kg, altura = PESO.medidas(leito)
    return "?" if kg is None else f"{_fmt(kg)} kg", "?" if altura is None else f"{_fmt(altura)} cm"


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


def _calc_debito(diurese_ml, dados, leito, meta, jan, trs=False):
    """Linha 'Débito urinário: … ml/kg/h em N h [KDIGO n pelo débito]'. Horas: `horas_balanco` ou a janela de 24 h.
    O estágio sai do número mostrado (2 casas), para não sair "0,50 [KDIGO 2]". Em TRS, só o débito (TRS já é 3)."""
    horas = leito.get("horas_balanco", meta.get("horas_balanco"))
    jan_bal = janela_do_balanco(leito, meta, jan)
    if horas is None and jan_bal == "24 h":
        horas = 24
    elif horas is None:  # balanço parcial: as horas que as células cobrem (28/11/2026)
        horas = (cobertura(leito) or {}).get("bal_horas")
    h, _ = _num(horas) if horas is not None else (None, None)
    if not h or not 1 <= h <= 24:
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
    """Tudo o que se tira de um leito: `cabecalho` ([linha do paciente, título]), `secoes` (as linhas da evolução),
    `celulas` (as células da grade da ficha-cola, não as da folha), avisos e contas.

    `secoes`: [(id, título, linhas), …], na ordem da evolução: abertura e antecedentes (título None), dispositivos,
    uso, exames_complementares, vitais, laboratorio, exame_fisico, evolucao, impressao, conduta. Seção sem linha fica de
    fora, menos `evolucao`: sem fonte, sai o título para ele escrever.

    `celulas["vitais"]`: {"PAS": {"valor": "132 - 88", "flags": ["1x < 90"]}, …}, sem unidade, na ordem da folha.
    `celulas["balanco"]`: [(nome, valor), …], na ordem do bloco, com unidade ("1.450 ml"); o BH leva o sinal colado
    ("+400 ml"; na evolução, "+ 400 ml") e a evacuação é o texto dela. Toda perda que entra na conta do BH está ali:
    as de diurese somadas em "Diurese", as fecais em "Evacuação", as outras com o nome inteiro. Dieta, suporte de O2,
    `outros_balanco`, débito urinário e bombas não são célula da grade.

    `peso_altura`: ("70 kg", "?"), o peso e a altura do cabeçalho da ficha-cola; "?" no que falta ou não se lê."""
    meta = meta or {}
    avisos = list(leito.get("avisos", []))
    vitais = leito.get("vitais", {})
    jan, av_jan = janela_efetiva(leito, meta)
    jan_bal = janela_do_balanco(leito, meta, jan)
    avisos += av_jan
    linhas = []
    cel_vitais, cel_balanco = {}, []

    def item_balanco(nome_item, valor):
        """O item do balanço entra na evolução e na grade de uma vez: nenhum fica só num lado. Na evolução, o nome é o
        que a folha dá; na grade, com a inicial maiúscula."""
        linhas.append(f"{nome_item}: {valor}")
        cel_balanco.append((nome_item[:1].upper() + nome_item[1:], str(valor).strip()))

    sup = _suporte_escrito(leito.get("sup_o2"))
    propria = _sup_linha_propria(sup) or "SpO2" not in vitais  # sem a linha do SpO2 não há parêntese para o suporte
    for nm in ORDEM_VITAIS:
        if nm not in vitais:
            continue
        tmax, tmin, flags, av, dx = resumo_vital(nm, vitais[nm])
        avisos += av
        if nm == "Dx":
            val = " / ".join(dx) if dx else f"{tmax} / {tmin}"
        else:
            val = f"{tmax} - {tmin}"
        cel_vitais[nm] = {"valor": val, "flags": [f[1:-1] for f in flags]}  # "[1x < 90]" -> "1x < 90"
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
    dados, av = _calc_peso(leito, _eh_vm(sup))
    avisos += av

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
        item_balanco("Evacuação", txt)
    outras = [(n, ml) for n, ml in bal["itens_perda"]
              if not re.search(r"diur|urin|svd|evacua|fezes", n, re.I)]
    debito, trs = None, _em_trs(leito)
    if any(DIURESE.search(n) for n, _ in bal["itens_perda"]):
        item_balanco("Diurese", f"{_fmt(diur)} ml")
        if dados:
            l_deb, debito, av = _calc_debito(diur, dados, leito, meta, jan, trs)
            avisos += av
            if l_deb:
                linhas.append(l_deb)
    for n, ml in outras:
        item_balanco(n, f"{_fmt(ml)} ml")
    linhas += leito.get("outros_balanco", [])
    if tem_bal:
        b = bal["balanco"]
        sinal, bh = "+" if b >= 0 else "-", f"{_fmt(abs(b))} ml"
        linhas.append(f"BH: {sinal} {bh}")  # fora do item_balanco: na grade, o sinal vai colado
        cel_balanco.append(("BH", sinal + bh))
    infusoes, av = _calc_infusoes(leito, dados)
    avisos += av
    if infusoes:
        linhas += ["Infusões:"] + [it["evolucao"] for it in infusoes]

    if tem_bal and not any(nm in (vitais or {}) for nm in ORDEM_VITAIS):
        # 05/12/2026 L02: a página dos sinais vitais não veio e o título dizia "Sinais vitais 24 h" sem vital nenhum
        titulo = f"Balanço {jan_bal}:"
    elif jan_bal == jan:
        titulo = f"{TITULOS['vitais']} {jan}:"
    else:
        titulo = f"Sinais vitais {jan} + balanço {jan_bal}:"
    data = meta.get("data")
    avisos += fixos.avisos(leito, data)
    secoes = [("abertura", None, fixos.abertura(leito)), ("antecedentes", None, fixos.antecedentes(leito)),
              ("dispositivos", TITULOS["dispositivos"], fixos.dispositivos(leito)),
              ("uso", TITULOS["uso"], fixos.uso(leito, data)),
              ("exames_complementares", TITULOS["exames_complementares"], fixos.exames_complementares(leito)),
              ("vitais", titulo, linhas)]
    clcr = None
    # 21/11/2026: a evolução sai sem "Terapias vigentes" (a ficha-cola já traz a prescrição). O campo `terapias`
    # continua no JSON: o motor conta os dias de ATB nele e as checagens o leem.
    for chave in ("laboratorio", "exame_fisico", "evolucao", "impressao", "conduta"):
        cont = leito.get(chave) or []
        cont = [c for c in (cont.split("\n") if isinstance(cont, str) else cont) if str(c).strip()]
        if chave == "laboratorio":
            cont, av = laboratorio_limpo(cont)
            avisos += av
        if chave == "exame_fisico":
            cont = [exame_limpo(c) for c in cont]
        if chave == "conduta":
            cont = conduta_limpa(cont)
        if chave == "impressao":
            cont = impressao_numerada(cont)
        if chave == "laboratorio" and cont and dados:
            l_clcr, clcr, av = _calc_clcr(cont, dados, trs)
            avisos += av
            if l_clcr:
                cont.append(l_clcr)
        secoes.append((chave, TITULOS[chave], cont))
    secoes = [sec for sec in secoes if sec[2] or sec[0] == "evolucao"]
    avisos = checagens.checar(leito) + avisos  # alergia × prescrição, TEV, duplicidade, suspenso: no topo
    return {"cabecalho": list(fixos.cabecalho(leito, meta)), "secoes": secoes, "avisos": avisos, "balanco": bal,
            "janela": jan, "janela_balanco": jan_bal,
            "peso": dados.get("peso"), "peso_altura": _peso_altura(leito), "pp": dados.get("pp"),
            "vc": dados.get("vc"), "debito": debito, "clcr": clcr, "infusoes": infusoes,
            "celulas": {"vitais": cel_vitais, "balanco": cel_balanco}}


def compactar(linhas):
    """Bloco de sinais vitais + balanço como a evolução imprime: um item por linha (29/11/2026: o Dr. desfez à mão a
    linha única de 02/11 nos leitos 02 e 03), com o débito urinário na linha da diurese. O motor guarda as linhas em
    `secoes`, uma por item; quem imprime a evolução passa por aqui."""
    out = []
    for l in (l.strip() for l in linhas if l and l.strip()):
        if l.startswith("Débito urinário") and out and out[-1].startswith("Diurese"):
            out[-1] += " | " + l
            continue
        out.append(l)
    return out


def render_leito(leito, meta=None):
    r = compute_leito(leito, meta)
    L = list(r["cabecalho"])
    for qual, titulo, linhas in r["secoes"]:
        L += [""] + ([titulo] if titulo else []) + (compactar(linhas) if qual == "vitais" else linhas)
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


def janela_efetiva(leito, meta):
    """Janela do título. Folha completa (07 a 05 h): "24 h". Folha parcial: a janela real ("07 - 19 h"); se faltou
    o começo (o diurno), ALERTA (erro de 11/10/2026); se só não chegou ao fim (noturno em curso), aviso. Recorte de
    turno pedido (meta.recorte ou leito.janela diferente de 24 h) é respeitado como está."""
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
ATB_DIA = re.compile(r"\((?:D(\?|\d+),\s*)?I:\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(\s*-\s*Atual)?\)", re.I)
D_SOLTO = re.compile(r"\(D(\?|\d+)\)")  # "(D3)" sem a data de início: o motor não recalcula, só confere
# campos de texto do leito por onde o D do ATB passa (todos, para a evolução e a ficha não se contradizerem)
TEXTOS_LEITO = ("terapias", "conduta", "evolucao", "impressao")
TEXTOS_FICHA = ("vigiar", "exames")


def dias_atb(texto, data, calculados=None):
    """Escreve o D de cada ATB '(D?, I: dd/mm)' ou '(D?, I: dd/mm/aa - Atual)' pela data do plantão. Devolve (texto,
    avisos).

    Trecho (entre ";") que diz "suspenso" não é recontado: o D final de um ATB suspenso fica como está.
    Início sem ano que daria mais de 60 dias (ex.: 20/10 num plantão de 19/10 = D364) não é escrito: fica o texto
    e vai para o Conferir. `calculados` (dict) recebe genérico → D, para conferir os "(Dn)" soltos depois."""
    avisos = []
    if not data:
        return texto, avisos

    def troca(m, trecho):
        escrito, d, mes, ano = m.group(1), m.group(2), m.group(3), m.group(4)
        inicio = ler_data(f"{d}/{mes}" + (f"/{ano}" if ano else ""), data)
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
        return f"(D{n}, I: {d}/{mes}" + (f"/{ano}" if ano else "") + (m.group(5) or "") + ")"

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
    adm = ler_data(adm_txt, data)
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


class _Preparado(dict):
    """O plantão preparado: um dict comum que se lembra dos avisos da contagem dos dias.

    Os avisos ficam num atributo, e não numa chave, para não entrarem no JSON gravado. Sem eles, contar de novo um
    texto já corrigido não acharia mais o D errado, e o aviso sumiria."""
    avisos_dias = ()


def preparar(payload):
    """O plantão com os dias calculados (ATB e UTI), sem alterar o recebido. Devolve (plantao, avisos 'Lxx: …').

    Preparar de novo não muda nada: o plantão que já saiu daqui volta ele mesmo, com os mesmos avisos. Por isso, quem
    muda uma data e quer os dias recontados parte do plantão cru; o `copy.deepcopy` do preparado continua preparado.
    Já o preparado refeito como dict comum (`dict()`, `.copy()`, ida e volta por JSON) é contado de novo: os dias saem
    iguais, mas os avisos de D corrigido se perdem.

    Campos de texto em string (com quebras de linha) viram lista. Linha de ficha fora do formato
    [rótulo, [itens]] fica como está (o validar acusa)."""
    if isinstance(payload, _Preparado):
        return payload, list(payload.avisos_dias)
    dados = copy.deepcopy(payload)
    meta = dados.get("meta", {})
    data = ler_data(meta.get("data"))
    leitos = dados.get("leitos", [dados] if "leito" in dados else [])
    avisos = []
    if meta.get("data") and not (data and re.fullmatch(r"\s*\d{1,2}/\d{1,2}/\d{4}\s*", str(meta["data"]))):
        avisos.append(f"meta.data \"{meta.get('data')}\" fora do formato dd/mm/aaaa: dias de ATB e de UTI não "
                      "calculados")
        data = None
    for leito in leitos:
        L = f"L{leito.get('leito', '?')}"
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
    dados = _Preparado(dados)
    dados.avisos_dias = tuple(dict.fromkeys(avisos))
    return dados, list(dados.avisos_dias)


def build(payload):
    """(texto da evolução, avisos) do plantão, cru ou preparado; os ALERTA vêm primeiro."""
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
        "leito": "01", "nome": "Paciente Demonstração", "idade_sexo": "60M", "dia_uti": "D5 UTI",
        "problemas": ["IC descompensada", "=> Fração de ejeção reduzida", "HAS"],
        "historia": ["HMA: dispneia progressiva há 3 dias."], "antecedentes": ["AP: HAS."],
        "muc": ["MUC: Carvedilol 25 mg 12/12 h."], "alergia": "nega", "peso_kg": 70, "altura_cm": 172,
        "dispositivos": [{"nome": "IOT"}, {"nome": "CVC", "sitio": "VJID", "inicio": "23/06/26"},
                         {"nome": "Cateter arterial"}, {"nome": "SVD", "inicio": "23/06", "fim": "25/06/26"},
                         {"nome": "SNE/SNG"}],
        "uso": {"dva": [], "sedacao": [], "antibioticos": [{"nome": "Ceftriaxona", "inicio": "24/06/26"}],
                "npt": False, "tne": False},
        "exames_complementares": ["- RX de tórax (23/06/26): congestão peri-hilar."],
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
        "laboratorio": ["HB: 9,8 => 9,5 g/dl | HT: 29 => 28 %", "CR: 6,4 => 3,5 mg/dl"],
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
