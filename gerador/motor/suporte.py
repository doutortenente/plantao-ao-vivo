# -*- coding: utf-8 -*-
"""suporte.py — o que o texto do suporte de O2 (`sup_o2`) diz que o paciente usa agora.

O texto conta a história do tubo em ordem ("extubado 27/12 em VNI, re-IOT 28/12"). Vale a última situação descrita:
  - saída do tubo ("extubado", "saiu da VM") que aconteceu: a negada ("não foi extubado"), a futura ("será extubado",
    "aguarda extubação") e a condicional ("se extubado") não contam;
  - depois da saída, o tubo citado de novo é volta ("re-IOT", "reintubado", "necessitou de IOT", "IOT desde 28/12"), a
    não ser que seja o tubo antigo: com a duração ("IOT por 5 dias"), com data anterior à da saída ou seguido do suporte
    novo ("extubado, IOT 28/12, cateter");
  - sem saída no texto, tubo ou ventilador citado é VM, mesmo ao lado de outro suporte ("VM noturna, macro de dia").
Quem usa: evolucao.py (`Sup O2:` em linha própria, peso predito e VC alvo).
"""
import re

AR_AMBIENTE = r"\b(?:ar\s+ambiente|AA)\b"
ESPONTANEA = r"\b(?:ventila|respira)\w*\s+espont[âa]ne\w*"
NAO_INVASIVA = re.compile(r"\b(VNI|VMNI|BiPAP|CPAP)\b|n[ãa]o[\s-]+invasiva", re.I)
ALTO_FLUXO = re.compile(r"\b(CNAF|CAF|HFNC)\b|alto[\s-]*fluxo", re.I)

_DATA = r"\d\d/\d\d(?:/\d+)?"
_TUBO = r"(?:\bre[\s-]?)?(?:\b|(?<=re))(?:[IT]OT\b|[ie]ntuba(?:d[oa]|[çc][ãa]o)\b|tubo\s+orotraqueal|novo\s+tubo)"
_VENTILADOR = r"\b(?:VMI?\b|ventila[çc][ãa]o(?!\s+(?:espont|n[ãa]o))(?:\s+mec[âa]nica)?|ventilador)"
_MODALIDADE = r"\b(?:PCV|VCV|PSV|SIMV|APRV|PRVC)\b"
_INVASIVO = rf"(?:{_TUBO}|{_VENTILADOR})"
_SEM_TUBO = r"(?:VNI|VMNI|BiPAP|CPAP|CNAF|ventila[çc][ãa]o\s+n[ãa]o[\s-]+invasiva)\b"
_CITA_VM = re.compile(rf"{_INVASIVO}|{_MODALIDADE}", re.I)
# o suporte sem tubo; "cateter venoso", "cateter arterial" são dispositivos
_O2 = re.compile(rf"{AR_AMBIENTE}|\bcateter\b(?!\s+(?:venoso|arterial|central|vesical))|\bCN\b|\b[óo]culos\b|"
                 r"\bO2\s+nasal\b|\btenda\b|\bm[áa]scara\b|\bventuri\b|\bmacro\w*|\b(?:CAF|HFNC)\b|\balto[\s-]*fluxo|"
                 rf"\b{_SEM_TUBO}", re.I)

# o que o texto cita e o paciente não usa: a saída do suporte sem tubo, o período fechado, o que passou
_FORA_DE_USO = re.compile(
    rf"\b(?:saiu|retirad[oa]|desmamad[oa]|desconectad[oa])\s+d[aeo]\s+{_SEM_TUBO}"
    rf"|\bap[óo]s\s+\d+\s*(?:dias?|d|horas?|h)\s+d[aeo]\s+(?:{_INVASIVO}|{_SEM_TUBO})"
    rf"|\bsem\s+(?:(?:indica[çc][ãa]o|crit[ée]rios?|necessidade)\s+(?:de|para)\s+)?(?:nova\s+)?"
    rf"(?:{_INVASIVO}|{_SEM_TUBO})"
    rf"|(?:{_INVASIVO}|\b{_SEM_TUBO})\s+(?:pr[ée]vi[oa]\b|\(?at[ée]\s+(?:ontem|{_DATA})"
    rf"|\(?(?:de\s+)?{_DATA}\s*(?:a|at[ée]|-)\s*{_DATA})", re.I)
# o que vem antes do tubo que não foi posto: "não necessitou de IOT", "risco de reintubação", "se piora, IOT"
_TUBO_NAO_POSTO = re.compile(
    r"\b(?:n[ãa]o\s+(?:(?:necessit|precis|requer|tem|h[áa]|foi|ser[áa]|est[áa]\s+mais|mais)\w*\s+)?"
    r"(?:(?:indica[çc][ãa]o|necessidade)\s+)?"
    r"|(?:risco|imin[êe]ncia|possibilidade|previs[ãa]o)\s+"
    r"|(?:avaliar|considerar|discutir|evitar|programar)\s+(?:a\s+)?(?:necessidade\s+)?"
    r"|(?<!-)(?:se|caso)\s+(?!mant|encontr)\w+(?:\s+\w+){0,2},?\s+)(?:de\s+|em\s+|com\s+|para\s+)?(?:nova\s+)?$", re.I)

_SAIDA = re.compile(rf"\bextubad[oa]\b(?:\s+d[aeo]\s+{_INVASIVO})?"
                    rf"|\b(?:saiu|retirad[oa]|desmamad[oa]|desconectad[oa])\s+d[aeo]\s+{_INVASIVO}"
                    r"|\bextuba[çc][ãa]o\b", re.I)
# o que vem antes da saída que não aconteceu: "ainda não foi", "será", "sem condições de ser", "previsto"
_NAO_SAIU = re.compile(
    r"\b(?:n[ãa]o\s+(?:\w+\s+){0,2}|ser[áa]\s+|previst[oa]\s+(?:para\s+)?(?:ser\s+)?"
    r"|(?:a|para|vai|pode|poder[áa]|deve|dever[áa]|aguarda\w*|(?<!depois )(?<!acaba )(?<!acabou )de)\s+ser\s+"
    r"|(?<!-)(?:se|quando|caso)\s+(?:for\s+)?"
    # antes de "extubação"
    r"|(?:aguarda\w*|program\w+|planej\w+|previs[ãa]o|avaliar|falha|falhou|tentativa|crit[ée]rios?|condi[çc][õo]es|para)"
    r"\s+(?:de\s+|da\s+|na\s+|a\s+|para\s+)?)$", re.I)
_SAIDA_FUTURA = re.compile(r"[^,;.]*\b(?:amanh[ãa]|programad|previst|planejad)", re.I)

_VOLTA = re.compile(r"\bre[\s-]?(?:[IT]OT|[ie]ntuba)|\bnov[oa]\s+(?:[IT]OT|intuba|tubo)"
                    r"|\b(?:volt|retorn|necessi|precis|requer|evolu)\w*\b[^,;.]*?" + rf"{_INVASIVO}"
                    rf"|{_INVASIVO}\s+(?:desde|novamente|de\s+novo|h[áa]\s+\d)", re.I)
_TUBO_ANTIGO = re.compile(r"\s+\(?(?:(?:por|durante)\s+)?\d+\s*(?:dias?|d|horas?|h)\b", re.I)
_DESMAME = re.compile(rf"\bdesmame\s+d[aeo]\s+{_INVASIVO}", re.I)


def _dia(txt):
    """O dia do trecho, até a pontuação: 1201 para "extubado em 01/12"; 9999 para hoje; None sem data."""
    trecho = re.match(r"[^,;.()]*", txt).group(0)
    m = re.search(r"\b(\d\d)/(\d\d)\b", trecho)
    if m:
        return int(m.group(2)) * 100 + int(m.group(1))
    return 9999 if re.search(r"\bhoje\b", trecho, re.I) else None


def _antes(a, b):
    """O dia `a` vem antes do `b`, com a virada do ano (31/12 antes de 01/01). Sem um dos dois, não se sabe: False."""
    if a is None or b is None or a == b:
        return False
    virou = 9999 not in (a, b) and abs(a - b) > 600
    return (a < b) != virou


def _saiu(m):
    """A saída do tubo achada no texto aconteceu."""
    antes, depois = m.string[:m.start()], m.string[m.end():]
    if _NAO_SAIU.search(antes) or _SAIDA_FUTURA.match(depois):
        return False
    if re.match(r"extuba[çc]", m.group(0), re.I):  # "VNI após extubação" é plano; "extubação 30/12, cateter", não
        o2 = _O2.search(antes)
        return bool(_O2.search(depois) or o2 and not _CITA_VM.search(antes[:o2.start()]))
    if not re.match(r"extub", m.group(0), re.I) and re.search(_TUBO, antes, re.I):  # só o ventilador saiu
        return bool(_O2.search(depois))
    return True


def _fora_do_tubo(sup):
    """A última situação do texto é sem tubo: saiu e não voltou."""
    saidas = [m for m in _SAIDA.finditer(sup) if _saiu(m)]
    if not saidas:
        return False
    antes, depois = sup[:saidas[-1].start()], sup[saidas[-1].end():]
    saida = _dia(depois)
    if re.search(r"\bTQT\b|traqueo", antes, re.I) and re.match(r"extub", saidas[-1].group(0), re.I):
        return False  # "PCV por TQT, extubado em 28/12": o tubo saiu, o ventilador ficou na TQT
    if any(_antes(saida, _dia(antes[m.end():])) for m in re.finditer(_INVASIVO, antes, re.I)):
        return False  # "reintubado 28/12 (extubado 27/12)"
    if any(not _antes(_dia(depois[m.end():]), saida) for m in _VOLTA.finditer(depois)):
        return False
    vm = [m for m in _CITA_VM.finditer(depois)
          if not _TUBO_ANTIGO.match(depois[m.end():]) and not _antes(_dia(depois[m.end():]), saida)
          and not (re.fullmatch(_MODALIDADE, m.group(0), re.I) and NAO_INVASIVA.search(depois))]
    return not vm or bool(_O2.search(depois[vm[-1].end():]))


def em_uso(sup):
    """O texto do suporte sem o que o paciente não usa mais, ou não usa."""
    sup = _FORA_DE_USO.sub(lambda m: m.group(0) if _NAO_SAIU.search(m.string[:m.start()]) else " ", sup or "")
    sup = re.sub(_INVASIVO, lambda m: " " if _TUBO_NAO_POSTO.search(m.string[:m.start()]) else m.group(0), sup, flags=re.I)
    if _fora_do_tubo(sup):
        return _CITA_VM.sub(" ", sup)
    sem_desmame = _DESMAME.sub(" ", sup)  # "desmame de VM; hoje cateter": o suporte de agora é o cateter
    if sem_desmame != sup and _O2.search(sem_desmame) and not re.search(rf"{_CITA_VM.pattern}|\bTQT\b", sem_desmame, re.I):
        return sem_desmame
    return sup


def eh_vm(sup):
    """Ventilação mecânica invasiva em uso: pelo nome, pela via (IOT, TOT) ou pela modalidade, que a VNI também usa."""
    sup = re.sub(ESPONTANEA, " ", em_uso(sup), flags=re.I)
    if re.search(rf"\bVMI?\b|IOT|{_TUBO}", sup, re.I):
        return True
    if NAO_INVASIVA.search(sup):
        return False
    return bool(re.search(_MODALIDADE, sup, re.I)
                or re.search(r"ventila", sup, re.I) and not re.search(AR_AMBIENTE, sup, re.I))


def escrito(sup):
    """"AA" quando o suporte é só ar ambiente, com ou sem "ventilação espontânea"; o resto sai como está no JSON."""
    resto = re.sub(rf"{AR_AMBIENTE}|{ESPONTANEA}|\b(?:ventila|respira)\w*|\bem\b|[\s.,;()]", "", sup or "", flags=re.I)
    return "AA" if not resto and re.search(AR_AMBIENTE, sup or "", re.I) else sup


def linha_propria(sup):
    """'Sup O2:' em linha própria depois do Dx: VM, VNI, VMNI, BiPAP, CPAP e alto fluxo. AA, cateter e máscara ficam entre
    parênteses no SpO2. O peso predito e o VC alvo seguem só para VM (`eh_vm`)."""
    uso = em_uso(sup)
    return eh_vm(sup) or bool(NAO_INVASIVA.search(uso) or ALTO_FLUXO.search(uso))
