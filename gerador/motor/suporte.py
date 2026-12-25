# -*- coding: utf-8 -*-
"""suporte.py — o que o texto do suporte de O2 (`sup_o2`) diz que o paciente usa agora.

O campo leva só o suporte atual com os parâmetros (docs/BRIEFING.md, parte 7), e o gerador/validar.py avisa quando ele
traz história. A leitura abaixo é a rede para o texto que chega com ela: decide a linha própria, o peso predito e o VC.

A história do tubo vem em ordem ("extubado 27/12 em VNI, re-IOT 28/12"). Vale a última situação descrita:
  - saída do tubo ("extubado", "saiu da VM") que aconteceu: a negada ("não foi extubado"), a futura ("será extubado",
    "aguarda extubação") e a condicional ("se extubado") não contam. O substantivo "extubação" só conta com prova:
    "após extubação", "extubação realizada", "autoextubação", ou data com o suporte novo e sem plano na oração. A que
    falhou ("sem sucesso"), a duvidosa ("extubado?") e a tentativa não contam, nem a que explica o tubo de agora
    ("re-IOT após extubação 27/12"). A dúvida também vem antes ("provável autoextubação", "? extubado"). Na dúvida, VM;
  - depois da saída, o tubo citado de novo é volta ("re-IOT", "reintubado", "necessitou de IOT", "IOT desde 28/12"), a
    não ser que seja o tubo antigo: com a duração ("IOT por 5 dias"), com data anterior à da saída ou seguido do suporte
    novo ("extubado, IOT 28/12, cateter"). Tubo com data posterior à da saída é volta, com qualquer resto. O suporte que
    falhou ("falha da VNI") e o cateter que é dispositivo (PiCCO, aspiração) não são suporte novo;
  - o infinitivo ("intubar") só é tubo com a ação feita antes ("precisou", "optou-se por"); sozinho é plano;
  - a modalidade depois da VNI é dela ("VNI, hoje PSV 8"), menos quando veio no lugar ("VNI, agora em PCV", "VNI, passou
    para PSV"): é VM. A PSV também é da VNI, e só a troca escrita a tira dela;
  - sem saída no texto, tubo ou ventilador citado é VM, mesmo ao lado de outro suporte ("VM noturna, macro de dia").
Quem usa: evolucao.py (`Sup O2:` em linha própria, peso predito e VC alvo).
"""
import re

AR_AMBIENTE = r"\b(?:ar\s+ambiente|AA)\b"
ESPONTANEA = r"\b(?:ventila|respira)\w*\s+espont[âa]ne\w*"
NAO_INVASIVA = re.compile(r"\b(VNI|VMNI|BiPAP|CPAP)\b|n[ãa]o[\s-]+invasiva", re.I)
ALTO_FLUXO = re.compile(r"\b(CNAF|CAF|HFNC)\b|alto[\s-]*fluxo", re.I)

_DATA = r"\d\d/\d\d(?:/\d+)?"
_TUBO = (r"(?:\bre[\s-]?)?(?:\b|(?<=re))(?:[IT]OT\b|[ie]ntub(?:ad[oa]|a[çc][ãa]o|ar|ou|amos|aram|ei)\b"
         r"|tubo\s+orotraqueal|novo\s+tubo)")
_VENTILADOR = r"\b(?:VMI?\b|ventila[çc][ãa]o(?!\s+(?:espont|n[ãa]o))(?:\s+mec[âa]nica)?|ventilador)"
_MODALIDADE = r"\b(?:PCV|VCV|PSV|SIMV|APRV|PRVC)\b"
_INVASIVO = rf"(?:{_TUBO}|{_VENTILADOR})"
_SEM_TUBO = r"(?:VNI|VMNI|BiPAP|CPAP|CNAF|ventila[çc][ãa]o\s+n[ãa]o[\s-]+invasiva)\b"
# o ventilador que substituiu a VNI: "VNI, evoluiu para PCV", "VNI, hoje TQT em PSV" e, menos na PSV, que a VNI também
# usa, só com o advérbio ou a data: "VNI, agora em PCV", "VNI agora em PCV", "VNI, em PCV desde 28/12". O verbo só conta
# com o destino: "VNI, evoluiu bem, PSV 8" e "VNI, passou a noite em PSV 8" são VNI
_TROCA = (r"(?:[,;.]\s|\be\s)[^,;.]*\bTQT,?\s+(?:em\s+|com\s+)?$"
          r"|\b(?:passou|passad[oa]|evolu\w+|convert\w+|trocad[oa]|piorou)\b[^,;.]*"
          r"\b(?:para|pra|p/|por|necessidade\s+de)\s*(?:o\s+|modo\s+)?$"
          r"|\b(?:convert\w+\s+em|passou\s+[aà])\s+$")
_AGORA = r"\b(?:agora|atualmente|no\s+momento|hoje)"
_TROCA_DA_VNI = re.compile(_TROCA, re.I)
_NO_LUGAR_DA_VNI = re.compile(rf"{_TROCA}|(?:[,;.]\s|\be\s)[^,;.]*(?:{_AGORA}|\b(?:ontem|{_DATA}))"
                              rf"|{_AGORA}\s+(?:em\s+|com\s+)?$", re.I)
_DESDE = re.compile(rf"[^,;.]*\bdesde\s+(?:{_DATA}|hoje|ontem|anteontem)", re.I)
_CITA_VM = re.compile(rf"{_INVASIVO}|{_MODALIDADE}", re.I)
# o suporte sem tubo; o cateter com nome de dispositivo (PiCCO, aspiração, venoso) não é suporte
_DISPOSITIVO = (r"(?:de\s+)?(?:venos|arterial|central|vesical|umbilical|pulmonar|peridural|epidural|duplo|triplo|picco"
                r"|(?:power)?picc|swan|shilley|aspira|hemodi[áa]l|di[áa]lise)")
_O2 = re.compile(rf"{AR_AMBIENTE}|\bcateter\b(?!\s+{_DISPOSITIVO})|\bCN\b|\b[óo]culos\b|"
                 r"\bO2\s+nasal\b|\btenda\b|\bm[áa]scara\b|\bventuri\b|\bmacro\w*|\b(?:CAF|HFNC)\b|\balto[\s-]*fluxo|"
                 rf"\b{_SEM_TUBO}", re.I)
_FALHOU = re.compile(r"\b(?:falh\w+|fal[êe]ncia|fracasso|intoler\w+|n[ãa]o\s+toler\w+|refrat[áa]ri\w+"
                     r"|sem\s+(?:resposta|melhora))"
                     rf"\s+(?:(?:ao?|à|com|em|d[aeo]|n[ao])\s+)?(?:{_O2.pattern})"
                     rf"|(?:{_O2.pattern})\s+(?:reservad[oa]|suspens[oa]|se|caso)\b", re.I)

# o que o texto cita e o paciente não usa: a saída do suporte sem tubo, o período fechado, o que passou
_FORA_DE_USO = re.compile(
    rf"\b(?:saiu|retirad[oa]|desmamad[oa]|desconectad[oa])\s+d[aeo]\s+{_SEM_TUBO}"
    rf"|\bap[óo]s\s+\d+\s*(?:dias?|d|horas?|h)\s+d[aeo]\s+(?:{_INVASIVO}|{_SEM_TUBO})"
    rf"|\bsem\s+(?:(?:indica[çc][ãa]o|crit[ée]rios?|necessidade)\s+(?:de|para)\s+)?(?:nova\s+)?"
    rf"(?:{_INVASIVO}|{_SEM_TUBO})"
    rf"|(?:{_INVASIVO}|\b{_SEM_TUBO})\s+(?:pr[ée]vi[oa]\b|\(?at[ée]\s+(?:ontem|{_DATA})"
    rf"|\(?(?:de\s+)?{_DATA}\s*(?:a|at[ée]|-)\s*{_DATA})", re.I)
# "paciente se adapta bem à VM", "segue se adaptando", "se mostra adaptado à VM": o "se" destes verbos é reflexivo, a não
# ser que abra um plano, com a vírgula ou o infinitivo antes do tubo ("se adapta mal, IOT", "se mostra cansaço ir à IOT")
_VERBO_REFLEXIVO = (r"(?:\w+ndo|fez|mant(?:[ée]m|[êe]m|eve|iveram)|sent(?:e|em|iu|iram)"
                    r"|(?:adapt|apresent|acopl|sincroniz|encontr|mostr|agit|comport)(?:am?|ou|aram)"
                    r"|benefici(?:am?|ou|aram)(?!\s+de\b))\b")
_SE_ABRE = r"(?<!-)(?<!paciente )(?<!pcte )(?<!pct )(?:se|caso)"
_SE = rf"{_SE_ABRE}(?!\s+{_VERBO_REFLEXIVO})"
_SE_PLANO = rf"{_SE_ABRE}(?!\s+{_VERBO_REFLEXIVO}(?:\s+(?!\w*[aei]r\b)\w+)*\s*$)"
# o que vem antes do tubo que não foi posto: "não necessitou de IOT", "risco de reintubação", "se piora, IOT"
_TUBO_NAO_POSTO = re.compile(
    r"\b(?:n[ãa]o\s+(?:(?:necessit|precis|requer|tem|h[áa]|foi|ser[áa]|est[áa]\s+mais|mais)\w*\s+)?"
    r"(?:(?:indica[çc][ãa]o|necessidade)\s+)?"
    r"|(?:risco|imin[êe]ncia|possibilidade|previs[ãa]o)\s+"
    r"|(?:avaliar|considerar|discutir|evitar|programar)\s+(?:a\s+)?(?:necessidade\s+)?"
    r"|quase\s+|limiar\s+(?:(?:muito\s+)?baixo\s+)?|(?:poss[íi]vel|prov[áa]vel|eventual|crit[ée]rios?)\s+"
    r"|(?:aguard\w+|(?<!\w )contra-?indicad[oa]|contra-?indica[çc][ãa]o)\s+(?:(?:à|ao|a|por)\s+)?(?!em\s|com\s)"
    rf"|{_SE}\s+(?!necess|precis|poss|toler)\w+(?:\s+(?!durante|dia|noite|sono)\w+){{3,5}},\s+"
    rf"|{_SE_PLANO}\s+\w+(?:(?:\s+\w+){{0,2}},?|(?:\s+\w+){{3}})\s+(?:(?:à|ao|a|na|no)\s+)?)"
    r"(?:de\s+|em\s+|com\s+|para\s+)?(?:nova\s+)?$", re.I)
# "material pronto para intubação" é preparo; "evoluiu para intubação", "levado para intubação" são o tubo posto
_PARA_INTUBAR = re.compile(r"\bpara\s+(?:a\s+)?(?:nova\s+)?$", re.I)
_FOI_INTUBAR = re.compile(r"\b(?:evolu|progred|convert|necessi|precis|requer|volt|retorn|levad|encaminhad|transferid"
                          r"|sedad|indicad)\w*\b[^,;.]*$", re.I)
# "precisou reintubar", "optou-se por intubar": a ação feita, na mesma oração, sem negação nem condição antes ou depois
_INFINITIVO = re.compile(r"ntubar$", re.I)
_FEZ_INTUBAR = re.compile(
    r"(?<!\bn[ãa]o )(?<!\bn[ãa]o se )(?<!\bse )(?<!\bse for )(?<!\bcaso )(?<!\bquando )(?<!\bn[ãa]o foi )(?<!\bn[ãa]o é )"
    r"\b(?:precis(?:ou|ando|aram)|necessit(?:ou|ando|aram)|opt(?:ou|ad[oa]|amos|ei)|decid(?:iu|id[oa]|imos|i)|necess[áa]ri[oa]"
    r"|(?:houve|com)\s+necessidade|(?<=[,;.] )necessidade|foi\s+preciso|t(?:eve|ive|ivemos|endo)\s+(?:de|que))\b"
    r"(?:-se)?(?:,(?:\s+(?!(?:n[ãa]o|sem|se|caso|quando)\b)\w+){1,3},)?"  # "optou-se, então, por"
    r"(?:\s+(?!(?:n[ãa]o|sem|antes|evitar|adiar|aguardar|pensar|considerar|discutir|avaliar)\b)\w+){0,2}\s+$", re.I)
# o tubo condicional ou programado, em quem usa outro suporte: "CNAF, IOT se piora", "VNI, IOT 28/12 se falha", "AA, IOT,
# se necessário". Depois da vírgula a condição fecha a oração: em "VM, se piora, prona" ela é de outra conduta
_CONDICAO = rf"(?:{_SE}|em\s+caso\s+de)\s+(?!TRE\b|[^,;.]*extub)"
_TUBO_SE = re.compile(rf"\s*(?:{_DATA}|hoje)?(?:\s+{_CONDICAO}|,\s+{_CONDICAO}\w+(?:\s+(?!\w*[aei]r\b)\w+){{0,4}}\s*(?:[;.]|$)"
                      r"|\s+programad[oa]\b(?![^,;.]*extub))", re.I)
_TUBO_DESCARTADO = re.compile(r"\s+(?:contra-?indicad|descartad)[oa]\b(?![^,;.]*extub)", re.I)

_SAIDA = re.compile(rf"\b(?:auto-?)?extubad[oa]\b(?:\s+d[aeo]\s+{_INVASIVO})?"
                    rf"|\b(?:saiu|retirad[oa]|desmamad[oa]|desconectad[oa])\s+d[aeo]\s+{_INVASIVO}"
                    r"|\b(?:auto-?)?extuba[çc][ãa]o\b", re.I)
# o que vem antes da saída que não aconteceu: "ainda não foi", "será", "sem condições de ser", "previsto"; ou da duvidosa:
# "provável autoextubação", "tentou autoextubação" e o "?" solto (em "28/12? extubado", a dúvida é da data)
_NAO_SAIU = re.compile(
    r"(?:^|(?<!\d/\d\d)[\s,;])\(?\?\)?\s*$"
    r"|\b(?:n[ãa]o\s+(?:\w+\s+){0,2}|ser[áa]\s+|previst[oa]\s+(?:para\s+)?(?:ser\s+)?"
    r"|(?:a|para|vai|pode|poder[áa]|deve|dever[áa]|aguarda\w*|(?<!depois )(?<!acaba )(?<!acabou )de)\s+ser\s+"
    r"|(?<!-)(?:se|quando|caso)\s+(?:for\s+)?"
    r"|quase\s+"
    # antes de "extubação"
    r"|(?:aguarda\w*|program\w+|planej\w+|previs[ãa]o|avaliar|falha|falhou|tentativa|crit[ée]rios?|condi[çc][õo]es"
    r"|para|p/|risco|evitar|prevenir|sem|prov[áa]vel|poss[íi]vel|suspeita|amea[çc]a|tentou|tentando)"
    r"\s+(?:de\s+|da\s+|na\s+|a\s+|para\s+)?)$", re.I)
_SAIDA_FUTURA = re.compile(r"[^,;.]*\b(?:amanh[ãa]|programad|previst|planejad)", re.I)

# a prova de que a "extubação" aconteceu, e o plano que tira a prova da data
_APOS = re.compile(r"\bp[óo]s[\s-]+(?:a\s+)?$|\bap[óo]s\s+(?:a\s+)?$", re.I)
_REALIZADA = re.compile(r"\s+(?:(?!n[ãa]o\b|ser)\w+\s+)?"
                        r"(?:realizad|efetuad|efetivad|ocorrid|acidental|bem[\s-]+sucedid)", re.I)
_PLANO = re.compile(rf"\b{_SE}\b|(?<!-)\b(?:quando|conforme|TRE|plan[oe]\w*|prepar\w*|program\w*|previst\w*|previs[ãa]o"
                    r"|avaliar|posterg\w*|adiad\w*|suspens\w*|cancelad\w*|protocol\w*|aguard\w*|poss[íi]vel|prov[áa]vel|amanh[ãa]"
                    r"|tentar|tentativa|pensar|confirmar|definir|a\s+ser|propo[sr]\w*|indica\w*"
                    r"|candidat\w*|crit[ée]rios?|condi[çc][õo]es|meta|objetivo|n[ãa]o)\b", re.I)

# "28/12?", com a dúvida na data; a extubação que não passou de tentativa; e a que não deu certo
_EM_DUVIDA = re.compile(rf"\s*\(?(?:em\s+)?(?:{_DATA}|hoje|ontem)?\)?\s*\(?\?(?![?/\d])", re.I)
_SO_TENTATIVA = re.compile(r"(?:[^,;.]*|\s*,\s*)\btentativa\b(?!\s+de\b)", re.I)
_NAO_DEU_CERTO = r"(?:sem\s+(?:sucesso|[êe]xito)|mal[\s-]*sucedid[oa]|falhou|fracassou|frustrad[oa])\b"
_EXTUBACAO_FALHOU = re.compile(rf"[^,;.]*(?:\b{_NAO_DEU_CERTO}|(?<!sem )\b(?:falha|insucesso|fracasso)\b"
                               rf"|,\s*{_NAO_DEU_CERTO})", re.I)
# o que liga o tubo de agora à saída anterior: "re-IOT 24 h após a extubação", "reintubado por autoextubação"
_MOTIVO = re.compile(r"\b(?:(?:p[óo]s|ap[óo]s|depois)[\s-]+"
                     r"(?:(?:an?|d[ae]|uma|nova|ser|ter|sido|\d+|h|horas?|d|dias?)\s+)*"
                     r"|(?:por|devido(?:\s+[aà])?)\s+(?:uma\s+)?)$", re.I)

_VOLTA = re.compile(r"\bre[\s-]?(?:[IT]OT|[ie]ntuba)|\bnov[oa]\s+(?:[IT]OT|intuba|tubo)"
                    r"|\b(?:volt|retorn|necessi|precis|requer|evolu)\w*\b[^,;.]*?" + rf"{_INVASIVO}"
                    rf"|{_INVASIVO}\s+(?:desde|novamente|de\s+novo|h[áa]\s+\d)", re.I)
_TUBO_ANTIGO = re.compile(r"\s+\(?(?:(?:por|durante)\s+)?\d+\s*(?:dias?|d|horas?|h)\b", re.I)
_DESMAME = re.compile(rf"\bdesmame\s+d[aeo]\s+{_INVASIVO}", re.I)


_ONTEM, _HOJE = 9998, 9999


def _dia(txt):
    """O dia do trecho, até a pontuação: 1201 para "extubado em 01/12" e "extubado (01/12)"; None sem data."""
    trecho = re.match(r"(?:\s*\((?=(?:em\s+|desde\s+)?(?:\d\d/|hoje|ontem)))?[^,;.()]*", txt, re.I).group(0)
    m = re.search(r"\b(\d\d)/(\d\d)\b", trecho)
    if m:
        return int(m.group(2)) * 100 + int(m.group(1))
    m = re.search(r"\b(?:hoje|(ontem))\b", trecho, re.I)
    return m and (_ONTEM if m.group(1) else _HOJE)


def _quando(m):
    """O dia do que `m` achou: a data depois dele ou, sem ela, a que abre a oração dele ("28/12: IOT", "hoje, IOT")."""
    antes = re.search(rf"(?:^|[,;.(])\s*(?:(?:no\s+)?dia\s+|em\s+)?({_DATA}|hoje|ontem)[\s,:-]*$",
                      m.string[:m.start()], re.I)
    return _dia(m.string[m.end():]) or (_dia(antes.group(1)) if antes else None)


def _antes(a, b):
    """O dia `a` vem antes do `b`, com a virada do ano (31/12 antes de 01/01). Quando não se sabe (sem um dos dois, ou
    "ontem" contra uma data), False."""
    if a is None or b is None or a == b:
        return False
    if max(a, b) >= _ONTEM:
        return a < b and (b == _HOJE or a >= _ONTEM)
    return (a < b) != (abs(a - b) > 600)


def _cita_o2(txt):
    """O texto cita um suporte sem tubo, fora o que falhou."""
    return bool(_O2.search(_FALHOU.sub(" ", txt)))


def _oracao(m):
    """A frase em volta de `m`, entre ponto e vírgula ou ponto final."""
    corte = r"[;.](?=\s|$)"
    return re.split(corte, m.string[:m.start()])[-1] + m.group(0) + re.split(corte, m.string[m.end():])[0]


def _vni_trocada(m):
    """O ventilador ou a modalidade que `m` achou veio no lugar da VNI citada antes. None sem VNI antes."""
    vni = list(NAO_INVASIVA.finditer(m.string[:m.start()]))
    if not vni:
        return None
    entre = m.string[vni[-1].end():m.start()]
    if m.group(0).upper() == "PSV":
        return bool(_TROCA_DA_VNI.search(entre))
    return bool(_NO_LUGAR_DA_VNI.search(entre) or re.search(r"[,;.]\s|\be\s", entre) and _DESDE.match(m.string[m.end():]))


def _invasivos(txt):
    """Os tubos e ventiladores citados no texto, sem a modalidade que é da VNI ("VNI em PSV")."""
    return [m for m in _CITA_VM.finditer(txt)
            if not (re.fullmatch(_MODALIDADE, m.group(0), re.I) and _vni_trocada(m) is False)]


def _explica_o_tubo(m):
    """A saída vem depois do tubo que ela motivou: "re-IOT após extubação 27/12", "reintubado (extubado 27/12)"."""
    antes, depois = m.string[:m.start()], m.string[m.end():]
    inicio = max((c.end() for c in re.finditer(r"[;.](?=\s|$)", antes)), default=0)
    voltas = list(_VOLTA.finditer(antes, inicio))
    motivo = _MOTIVO.search(antes) or re.search(r"\(\s*$", antes)
    if not motivo and voltas and re.search(r"extuba[çc]", m.group(0), re.I):  # "re-IOT no dia seguinte à extubação"
        motivo = re.compile(r"(?!\s+e\s)[^,(]*$").match(antes, voltas[-1].end())
    tubos = voltas + [t for t in _invasivos(antes) if t.start() >= inicio
                      and not re.fullmatch(r"ventila[çc][ãa]o", t.group(0), re.I)]
    if not motivo or not tubos:
        return False
    tubo = max(tubos, key=lambda t: t.end())
    entre = antes[tubo.end():motivo.start()]
    if _cita_o2(antes[tubo.end():]) or _antes(_quando(tubo), _quando(m)):
        return False
    if voltas:
        return True
    if motivo.group(0).startswith("(") or _TUBO_ANTIGO.match(entre) and entre.rstrip().endswith(","):
        return False  # "IOT 22/12 (extubado)", "IOT por 5 dias, após ser extubado"
    return not (entre.rstrip().endswith(",") and _cita_o2(depois))  # "IOT, após extubação 27/12, VNI"


def _extubacao_feita(m):
    """O substantivo "extubação" fala do que aconteceu; o resto é plano ("IOT, extubação em VNI")."""
    antes, depois = m.string[:m.start()], m.string[m.end():]
    if _EXTUBACAO_FALHOU.match(_FALHOU.sub(" ", depois)) or _SO_TENTATIVA.match(depois):
        return False
    if re.match(r"auto", m.group(0), re.I) or _REALIZADA.match(depois):
        return True
    apos, o2, vm = _APOS.search(antes), _O2.search(antes), _invasivos(antes)
    if apos and (not vm or o2 and o2.start() < vm[0].start()):
        return True
    if _quando(m) in (None, _HOJE) or _PLANO.search(_FALHOU.sub(" ", _oracao(m))):
        return False
    # a data só prova com o suporte sem tubo: depois dela, antes sem tubo, ou "IOT, VNI após extubação 27/12"
    return _cita_o2(depois) or bool(o2 and not vm) or bool(apos and _cita_o2(antes[vm[-1].end():]))


def _saiu(m):
    """A saída do tubo achada no texto aconteceu, e o texto não fala do tubo que veio depois dela."""
    antes, depois = m.string[:m.start()], m.string[m.end():]
    if (_NAO_SAIU.search(antes) or _SAIDA_FUTURA.match(depois) or _EM_DUVIDA.match(depois)
            or _explica_o_tubo(m)):
        return False
    if re.search(r"extuba[çc]", m.group(0), re.I):
        return _extubacao_feita(m)
    if re.match(rf"[^,;.]*\b{_NAO_DEU_CERTO}", depois, re.I) and not _cita_o2(depois):
        return False
    if "extub" not in m.group(0).lower() and re.search(_TUBO, antes, re.I):  # só o ventilador saiu
        return _cita_o2(depois)
    return True


def _voltou_depois(m, saida):
    """O tubo citado depois da saída tem data posterior à dela, ou é de hoje e a saída não."""
    dia = _quando(m)
    return _antes(saida, dia) or dia == _HOJE != saida or dia == _ONTEM and saida is not None and saida < _ONTEM


def _fora_do_tubo(sup):
    """A última situação do texto é sem tubo: saiu e não voltou."""
    saidas = [m for m in _SAIDA.finditer(sup) if _saiu(m)]
    if not saidas:
        return False
    ultima = saidas[-1]
    saida = _quando(ultima)
    if re.search(r"\bTQT\b|traqueo", sup[:ultima.start()], re.I) and "extub" in ultima.group(0).lower():
        return False  # "PCV por TQT, extubado em 28/12": o tubo saiu, o ventilador ficou na TQT
    antes = sup[:ultima.start()]
    if any(_antes(saida, _dia(antes[m.end():])) for m in re.finditer(_INVASIVO, antes, re.I)):
        return False  # "reintubado 28/12 (extubado 27/12)"
    if any(not _antes(_dia(sup[m.end():]), saida) for m in _VOLTA.finditer(sup, ultima.end())):
        return False
    vm = [m for m in _CITA_VM.finditer(sup, ultima.end())
          if not _TUBO_ANTIGO.match(sup[m.end():]) and not _antes(_quando(m), saida)
          and not (re.fullmatch(_MODALIDADE, m.group(0), re.I) and not _vni_trocada(m)
                   and NAO_INVASIVA.search(sup[ultima.end():]))]
    if any(_voltou_depois(m, saida) for m in vm if not re.fullmatch(r"ventila[çc][ãa]o", m.group(0), re.I)):
        return False
    return not vm or _cita_o2(sup[vm[-1].end():])


def _nao_posto(m):
    """O tubo ou o ventilador citado não foi posto: negado, em risco, em preparo ou condicional."""
    antes, depois = m.string[:m.start()], m.string[m.end():]
    if _INFINITIVO.search(m.group(0)) and not _FEZ_INTUBAR.search(antes):
        return True
    if (_TUBO_NAO_POSTO.search(antes) or _TUBO_DESCARTADO.match(depois)
            or _O2.search(antes) and _TUBO_SE.match(depois)):
        return True
    return bool("ntuba" in m.group(0).lower() and _PARA_INTUBAR.search(antes) and not _FOI_INTUBAR.search(antes))


def em_uso(sup):
    """O texto do suporte sem o que o paciente não usa mais, ou não usa."""
    sup = _FORA_DE_USO.sub(lambda m: m.group(0) if _NAO_SAIU.search(m.string[:m.start()]) else " ", sup or "")
    sup = re.sub(_INVASIVO, lambda m: " " if _nao_posto(m) else m.group(0), sup, flags=re.I)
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
        return any(_vni_trocada(m) for m in re.finditer(rf"{_MODALIDADE}|\bventilador\b", sup, re.I))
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
