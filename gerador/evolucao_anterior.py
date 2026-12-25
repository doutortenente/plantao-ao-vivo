#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evolucao_anterior.py — lê a evolução ou a nota de admissão anterior (.docx ou .txt) e devolve, por leito, o que o
plantão copia dela, nas formas do contrato (gerador/schema-plantao.md).

  nome, documento, data     → de quem é ("" se o cabeçalho não diz), "evolução" ou "admissão", e o dia ("dd/mm/aa",
                              ou "?" se o documento não diz)
  admissao_uti              → "dd/mm/aaaa": a data da nota de admissão ou, na evolução, a do documento menos os dias da
                              abertura ("em 5º dia" = 4 dias antes). O motor conta o dia de UTI a partir dela
  internacao, problemas     → a frase da abertura, quando não é "internação em UTI" (com o conector, quando não é "por
                              quadro de"), e os problemas sem o número
  historia, antecedentes,   → as linhas com o rótulo que têm; da admissão saem o retrato da chegada
  muc, alergia                ("Admissão (<data>): ...") e os sinais vitais da chegada. Alergias em lista: "A; B"
  peso_kg, altura_cm        → o peso e a altura, em qualquer das formas da linha "Peso:"
  ordem_antecedentes        → a ordem desses blocos no documento, só quando não é a do docs/BRIEFING.md
  dispositivos, uso         → objetos do contrato. Dispositivo retirado que o motor escreveria de outro jeito
                              ("(02/02/25-03/03/25)"), com ou sem troca, fica texto, e sai igual; a ficha lê do texto
                              o que entrou no lugar. Dispositivo em outra forma fica texto e
                              avisa; linha do Uso em outra forma vai para uso_nao_lido, avisa, e o item fica fora de
                              `uso` (nunca vira "Não.")
  linhas_da_fonte           → linhas de peso, alergias e uso escritas em outra forma que a do motor ("ALERGIAS: Nega.",
                              itens com "||"), com o valor que cada uma diz: o motor repete a linha enquanto o valor
                              for o mesmo. Fica de fora a que só traz o antibiótico em uso: sai na forma do motor
  exames_complementares     → uma linha por exame, com os títulos de grupo
  exame_fisico              → cópia literal (o Dr. altera ao "canetar"; só sai o que ficou falso)
  plano_anterior            → o motor alerta droga que o plano mandou suspender e continua prescrita
  laboratorio_anterior      → o anterior da série "anterior => atual" (labs.py)
  impressao_anterior        → a leitura de ontem, para atualizar com os números do dia
  texto_conservado          → as linhas, com o título, das seções do dia nos títulos de antes de 20/12/2026 ("Evolução:",
                              "Eventos <N> h:", "Terapias vigentes:", "#CONTROLES"): texto para consulta, fora do JSON

Leitos: linha "LEITO 99 …", "02 - NOME" ou "7 - NOME". Toda linha tem destino: um bloco; um aviso que a cita; ou, sem
aviso, o que muda a cada plantão: sinais vitais + balanço e "Evolução / Eventos", só depois de os blocos fixos
acabarem (sem Dispositivos nem Uso no documento, o que vem logo depois da história vira aviso), o retrato e os sinais
vitais da chegada na admissão, a linha CLCR, que o motor calcula, e o risco entre os leitos ("---"). Linha sem destino
vira aviso no fim da leitura. Vira aviso também o bloco do dia que abre antes de Dispositivos/Uso ("Condutas:" no meio
da HMA) ou que traz "AP:", "Alergias:".

Uso: python3 gerador/evolucao_anterior.py anterior.docx   → JSON {"leitos": {...}, "avisos": [...]}
"""
import copy
import json
import re
import sys
import unicodedata
from collections import deque
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path

import motor

LEITO = re.compile(r"^\s*(?:LEITO\s+(\d{1,3})\b|(\d{2,3})\s+[-–—]\s+[A-ZÀ-Ú])")
# "7 - NOME": lista numerada com hífen tem a mesma cara, por isso _leito olha também a linha seguinte
LEITO_UM_DIGITO = re.compile(r"^\s*(\d)\s+[-–—]\s+[A-ZÀ-Ú]")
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
TITULO_DO_DOCUMENTO = re.compile(r"^(?:EVOLU[CÇ][AÃ]O|(ADMISS[AÃ]O))\b[^:]*$|\b[Ee]volu[cç][aã]o (?:diurna|noturna)\b")
# o título com unidade, turno ou data: "ADMISSÃO (30/12/25)" e "EVOLUÇÃO / EVENTOS 24 H" são seção do mesmo leito.
# "Evolução diurna" só conta sem outra palavra em minúsculas: "Rever na evolução noturna" é texto
TITULO_COMPLETO = re.compile(r"^(?:EVOLU[CÇ][AÃ]O|ADMISS[AÃ]O)\b"
                             r"(?=.*\b(?:(?:UTI|DIURNA|NOTURNA)\b|(?<!\()\d{2}[/-]\d{2}[/-]\d{2}))[^:]*$"
                             r"|^(?=.*(?:\bUTI\b|\d{2}[/-]\d{2}[/-]\d{2}))"
                             r"[^:a-z]*[Ee]volu[cç][aã]o (?:diurna|noturna)\b[^:a-z]*$")
# títulos de seção, sem acento e sem ":"
SECOES = {
    "dispositivos": re.compile(r"^dispositivos( invasivos)?$"),
    "uso": re.compile(r"^uso$"),
    "exames_complementares": re.compile(r"^exames (complementares|externos|previos)$"),
    "exame_fisico": re.compile(r"^exame fisico( geral)?$"),
    "laboratorio_anterior": re.compile(r"^(laboratorio( \(?\d.*)?|exames laboratoriais)$"),
    "impressao_anterior": re.compile(r"^impressao( / problemas ativos| diagnostica)?$"),
    "plano_anterior": re.compile(r"^(plano( terapeutico)?( e condutas?)?|condutas?)$"),
    "fora": re.compile(r"^(sinais vitais|evolucao|eventos|intercorrencias|terapias vigentes)\b"),  # refeito a cada dia
}
# o título dos sinais vitais do dia: "Sinais vitais" e só janela, balanço ou admissão até o fim, os dois-pontos ou o
# primeiro sinal vital. "Sinais vitais estáveis durante a TC." é frase, e "na chegada ao PS:" é história
SINAIS_VITAIS = re.compile(r"""sinais\ vitais\s*(?: \+ | e\ balanco\b ) | sinais\ vitais\b
    (?: [\s\d/()+.,–—-] | (?<=\d):(?=\d)
      | \b(?:e|da|das|do|de|na|a|as|ate|h|hs|horas|ultimas|balanco|hidrico|bh|admissao|uti|diurno|noturno|plantao)\b )*
    (?: : | $ | \b(?:pa|pas|pad|pam|fc|fr|spo2|sato2|sat|tax|temp|dx)\b )""", re.X)
# "Evolução / Eventos 24 h:", "Intercorrências do plantão:"; "Evolução na enfermaria:" é história
SECAO_DO_DIA = re.compile(r"^(?:evolucao|eventos|intercorrencias|terapias vigentes)\b(?:[^a-z]"
                          r"|\b(?:eventos|intercorrencias|e|d[aeo]s?|n[ao]s?|ultimas|h|hs|horas|plantao|turno|noite|dia)\b)*$")
EVENTOS_COM_JANELA = re.compile(r"\beventos\b(?:[^a-z]|\b(?:[dn]as|ultimas)\b)*\d\s*h")
CONTROLES = re.compile(r"^#\s*controles\s*:?$")  # os sinais vitais e o balanço, em linhas curtas
# laboratório com rótulo e resultado, no meio dos sinais vitais ou dos eventos: "Laboratório com melhora." é prosa
ROTULO_DO_LABORATORIO = re.compile(r"(?:laboratorio|exames laboratoriais)\b"
                                   r"(?:\([^)]*\)|[^:.(]|(?<=\d):(?=\d)){0,40}:(?!\d)")
# título do laboratório com mais que data, hora e turno
LABORATORIO_COM_TEXTO = re.compile(r"\D*\d(?!(?:[\W\d_]|(?<=\d)hs?\b|\bD\d+\b|\b(?:h|hs|horas|e|a|as|às|de|do|dia|plant[aã]o"
                                   r"|diurno|noturno|manh[aã]|tarde|noite|coleta|colhido)\b)*$)", re.I)
# rótulos dos blocos de texto que ele mantém de um dia para o outro
ADMISSAO = re.compile(r"^admissao\b[^:\d(]{0,30}(\([^)]*\))?\s*(:(?!\d)|$)")
RETRATO_DA_CHEGADA = re.compile(r"^admissao\s*(\((\?|[^)]*\d)[^)]*\)\s*:|:?$)")  # "Admissão (<data>): ..."
ROTULOS = {
    "historia": re.compile(r"^(historia\b[^:]{0,60}(:|$)|(hma|hpma|hda|hap)\s*:"
                           r"|re-?admissao\b[^:\d(]{0,30}(\([^)]*\))?\s*(:(?!\d)|$))"),
    "antecedentes": re.compile(r"^(ap\s*:|antecedentes\b[^:]{0,40}(:|$))"),
    "muc": re.compile(r"^(muc\s*:|(medicacao|medicacoes|medicamentos?)\b[^:]{0,40}\bdomiciliar(es)?\b[^:]{0,20}(:|$))"),
    "alergia": re.compile(r"^alergias?\b[^:]{0,60}:"),
}
# só este rótulo sai da linha; em "Alergia a dipirona: urticária" o agente vem antes dos dois-pontos: a linha fica inteira
ALERGIA_SEM_AGENTE = re.compile(r"^alergias?(?:\s*\(?\b(?:medicamentosas?|conhecidas?|referidas?|e restricoes"
                                r"|a (?:medicamentos|medicacoes))\b\)?)*\s*:")
TEXTO_LIVRE = ("cabecalho", "problemas", "historia", "antecedentes", "muc", "alergia", "chegada")
BLOCOS_FIXOS = TEXTO_LIVRE + ("dispositivos", "uso", "exames_complementares")
BLOCOS_DO_DIA = ("laboratorio_anterior", "exame_fisico", "impressao_anterior", "plano_anterior")
LISTAS = ("problemas", "historia", "antecedentes", "muc", "dispositivos", "uso_nao_lido", "exames_complementares",
          "exame_fisico", "plano_anterior", "laboratorio_anterior", "impressao_anterior")
# do que `ler` devolve, o que entra no JSON do plantão com a mesma chave
NO_CONTRATO = ("nome", "admissao_uti", "internacao", "problemas", "historia", "antecedentes", "muc", "alergia", "peso_kg",
               "altura_cm", "ordem_antecedentes", "linhas_da_fonte", "dispositivos", "uso", "exames_complementares",
               "exame_fisico", "plano_anterior")
ABERTURA = re.compile(r"^Paciente\b(?P<antes>.*?)\bem\s+(?P<dia>\d+|\?)\s*[ºo°ª]?\s*dias?\s+(?:de\s+)?"
                      r"(?P<internacao>.+?),?\s+(?P<conector>(?:por|devido)(?:\s+ao?)?\s+quadros?\s+de)"
                      r"\s*:?\s*(?P<resto>.*)$", re.I)
NUMERO_DA_LISTA = re.compile(r"^\d{1,2}\s*[.)–-](?!\d)\s*")  # "10-12 dias de febre" não é item
# linha que o motor acrescenta ao Laboratório: é conta, não resultado de exame
CONTA_DO_MOTOR = re.compile(r"^CLCR \(Cockcroft-Gault\):")
# linha do peso, nos antecedentes ou (evoluções de antes de 24/12/2026) nos sinais vitais. A fonte entre parênteses
# (FONTE), o peso predito e o IMC se largam; outro texto entre parênteses vira aviso. No exame, no plano e no
# laboratório, "Peso:" é texto dele e é copiado
FONTE = (r"\((?:[^\w()]|\d|\b(?:aprox\w*|estimad[oa]|aferid[oa]|referid[oa]|informad[oa]|medid[oa]|calculad[oa]|atual"
         r"|balan[cç]a|leito|maca|altura|joelho|f[oó]rmula|visual|fam[ií]lia|familiar(?:es)?|filh[oa]|espos[oa]"
         r"|acompanhante|paciente|prontu[aá]rio|admiss[aã]o|enfermagem|nutri[cç][aã]o|uti|ps|vc|kg|ml|cm|m|h|e|em|[ao]"
         r"|d[aeo]|n[ao]|pel[ao]|por|segundo|conforme)\b)*\)")
# entre "Peso" e os dois-pontos ("estimado", "atual (balança)"); o validador recusa as mesmas formas no texto
QUALIFICADOR = rf"(?:\s+(?:aprox\w*|estimad[oa]|aferid[oa]|referid[oa]|atual)\.?|\s*{FONTE}){{0,2}}"
LINHA_DO_PESO = re.compile(rf"(?:^|(?:\||//)\s*)((?:composicao corporal|peso|altura){QUALIFICADOR}\s*:.*)$")
# outra forma ("Peso habitual: 80 kg há 3 meses", "Altura 2 m de queda") pode ser história: fica como está, com aviso
PESO_EM_OUTRA_FORMA = re.compile(r"(?:^|(?:\||//)\s*)((?:composicao corporal|peso|altura)\b"
                                 r"[^|]*?(?::|\d\s*(?:kg|cm|m)\b).*)$")
PESO_CALCULADO = re.compile(r"\b(?:Peso (?:predito|ideal)|IMC)\b\s*:?\s*"
                            rf"(?:(?:\d+(?:[.,]\d+)?|\?)\s*(?:kg(?:/m[2²])?)?(?:\s*{FONTE})?)?", re.I)
PESO = re.compile(rf"\bpeso\b{QUALIFICADOR}\s*:?\s*(\d+(?:[.,]\d+)?)\s*kgs?\b(?:\s*{FONTE})?", re.I)
ALTURA = re.compile(rf"\baltura\b{QUALIFICADOR}\s*:?\s*(\d+(?:[.,]\d+)?)\s*(?:cm|m)?\b", re.I)
# o que sobra da linha do peso e só fala da medida ("(estimada)", "? kg"): vira aviso, sem ir para bloco nenhum
SO_DA_MEDIDA = re.compile(r"\([^)]*\)|\b(?:kg|cm|m|aprox\w*|estimad[oa]|aferid[oa]|referid[oa])\b|[\W\d_]", re.I)
SEPARADOR = re.compile(r"(?:[|.,;]|//)\s*(?=[a-z])")
MARCADOR = re.compile(r"^(?:[-–—•*]|\d{1,2}\s*[.)–-](?!\d))\s*")

DATA = r"(?:\d{2}/\d{2}/\d{2}(?:\d{2})?|\?)"
DISPOSITIVO = re.compile(rf"""^(?P<nome>.+?)\s+[-–—]\s+(?:
    N[ãa]o\.?
  | (?:Sim\s*\((?:(?P<sitio>[^()]+?)\s+[-–—]\s+)?(?P<inicio>{DATA})\)
     | N[ãa]o\.?\s*\((?:(?P<sitio_ret>[^()]+?)\s+[-–—]\s+)?(?P<inicio_ret>{DATA}|\d{{2}}/\d{{2}})\s+a\s+(?P<fim>{DATA})\))
    (?:\s*=>\s*(?P<troca>[^()]+?)\s*\((?P<data_troca>{DATA})\))?
)\.?$""", re.I | re.X)

# o retirado nas outras formas que ele escreve: hífen no período e, depois do "=>", o que entrou no lugar, presente (uma
# data) ou também retirado (período)
DIA = r"(?:\d{2}/\d{2}(?:/\d{2}(?:\d{2})?)?|\?)"
PERIODO = rf"\((?:[^()]+?\s+[-–—]\s+)?{DIA}(?:\s+a\s+|\s*[-–—]\s*){DIA}\)"
RETIRADO = re.compile(rf"^(?:(?!\s[-–—]\s|=>)[^|()])+\s+[-–—]\s+N[ãa]o\.?\s*{PERIODO}"
                      rf"(?:\s*=>\s*[^()|]+?\s*(?:{PERIODO}|\((?:[^()]+?\s+[-–—]\s+)?{DIA}\)))?\.?$", re.I)
RISCO = re.compile(r"[-–—_=*]{3,}")  # a linha que separa um leito do outro

ITENS_DO_USO = {
    "dva": r"drogas? vasoativas?|dva", "sedacao": r"sedacao", "antibioticos": r"antibioticos?|atb",
    "antibioticos_previos": r"(?:=>\s*)?previos(?: nesta internacao)?", "npt": r"npt", "tne": r"tne",
    "hemocomponentes": r"hemocomponentes",
}
ROTULO_DO_USO = re.compile("^(?:" + "|".join(f"(?P<{k}>{rx})" for k, rx in ITENS_DO_USO.items()) + r")\s*:\s*")
SEPARA_ITENS = re.compile(r"\s*\|\|?\s*(?=(?:" + "|".join(ITENS_DO_USO.values()) + r")\s*:)")
CURSO = re.compile(r"\s*([^()]+?)\s*\(([^()]*)\)\s*(?:(?:\+|//?|[,;]|e\b)(?=\s*\S)|\.?$)")
EM_USO = re.compile(rf"^(?:D\s?(?:\d+|\?)\s*,\s*)?(?:D?I\s*:\s*)?({DATA})(?:\s*[-–—]\s*Atual)?$", re.I)
# "04/04 a 05/05/26": o ano do início é o do fim
ENCERRADO = re.compile(rf"^(?:({DATA}|\d{{2}}/\d{{2}}(?=.*/\d{{2}}/))\s+(?:a|[-–—])\s+({DATA})|({DATA})\s+Apenas)$",
                       re.I)
SO_A_DATA = re.compile(rf"^({DATA})$")
DOSE = re.compile(r"\d\s*(?:mg|mcg|µg|ug|g|ml|ui|u|meq|gts?)\b|\b\d{1,2}/\d{1,2}\s*h|\b\d+\s*x\s*/\s*dia"
                  r"|\b(?-i:EV|IV|VO|SC|IM)\b", re.I)


def _norm(txt):
    s = unicodedata.normalize("NFD", txt.strip().lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _titulo(linha):
    """Nome da seção se a linha for um título ('Exame físico:'), "outra" se for um título desconhecido, senão None."""
    s = linha.strip()
    if not s.endswith(":") or len(s) > 60 or not s[0].isalpha():
        return None
    base = _norm(s[:-1])
    for chave, rx in SECOES.items():
        if rx.match(base):
            return chave
    return "outra"


def _data(txt):
    """A primeira data completa do texto ("01/01/26", "01-01-2026"), ou None."""
    for d, m, a in re.findall(r"(?<!\d)(\d{2})[/-](\d{2})[/-](\d{4}|\d{2})(?!\d)", txt):
        try:
            return date(int(a) if len(a) == 4 else 2000 + int(a), int(m), int(d))
        except ValueError:
            continue
    return None


def _aa(data):
    """A data como o contrato escreve: "30/12/2025" -> "30/12/25"."""
    return data[:6] + data[8:] if len(data) == 10 else data


def tem_dose(txt):
    """O texto traz dose, via ou intervalo ("2 g EV 1x/dia")? No Uso ficam só nome e data."""
    return bool(DOSE.search(txt))


def _linha_seguinte(linhas, i):
    """A primeira linha com texto depois da linha i, ou ""."""
    return next((x.strip() for x in linhas[i + 1:] if x.strip()), "")


def _leito(linhas, i, secao):
    """(número com 2 dígitos, onde ele acaba) se a linha i abre um leito, senão None."""
    m = LEITO.match(linhas[i])
    if m:
        return (m.group(1) or m.group(2)).zfill(2), m.end(m.lastindex)
    m = LEITO_UM_DIGITO.match(linhas[i])
    if not m:
        return None
    seguinte = _linha_seguinte(linhas, i)
    abre = TITULO_COMPLETO.match(seguinte) or (secao != "problemas" and ABERTURA.match(seguinte))
    return (m.group(1).zfill(2), m.end(1)) if abre else None


def _ler_peso(txt):
    """({peso_kg, altura_cm} lidos, o que sobrou da linha)."""
    lido, resto = {}, PESO_CALCULADO.sub("", txt)
    for campo, rx in (("peso_kg", PESO), ("altura_cm", ALTURA)):
        m = rx.search(resto)
        if m:
            v = float(m.group(1).replace(",", "."))
            if campo == "altura_cm" and v < 3:  # em metros
                v = round(v * 100, 1)
            lido[campo] = int(v) if v.is_integer() else v
            resto = resto[:m.start()] + resto[m.end():]
    resto = re.sub(rf"^\s*composi[cç][aã]o corporal{QUALIFICADOR}\s*:?", "", resto, flags=re.I)
    return lido, resto.strip(" |/.,;:-")


def _tem_rotulo(base):
    """O texto (sem acento, minúsculo) começa com o rótulo de um bloco ("alergias:", "muc:")?"""
    return any(m and m.group().endswith(":") for m in (rx.match(base) for rx in ROTULOS.values()))


def _separar_rotulos(txt):
    """["Peso: 70 kg", "MUC: AAS.", "Alergias: Dipirona"] de "Peso: 70 kg | MUC: AAS. | Alergias: Dipirona"."""
    base = _norm(txt)
    cortes = [0] + [m.end() for m in SEPARADOR.finditer(base) if _tem_rotulo(base[m.end():])] + [len(txt)]
    return [txt[a:b].strip(" |/,;") for a, b in zip(cortes, cortes[1:])]


def _rotulo_no_bloco_do_dia(linha, bloco):
    """A linha de um bloco do dia traz rótulo de bloco fixo ("Alergias:")? No exame, "AP:" é o aparelho pulmonar."""
    partes = [_norm(x) for x in _separar_rotulos(linha)]
    return any(_tem_rotulo(x) and not (bloco == "exame_fisico" and re.match(r"ap\s*:", x)) for x in partes)


def _ler_dispositivo(linha):
    """O objeto do contrato, ou None se a linha está em outra forma."""
    m = DISPOSITIVO.match(re.sub(r"^[-•]\s+|\s+(?=\.$)", "", linha))
    if not m or re.search(r"\s[-–—]\s|\||=>", m["nome"]):  # "IOT - Não. CVC - Não.": mais que um nome
        return None
    sitio = m["sitio"] or m["sitio_ret"]
    if sitio and re.search(r"\d{2}/\d{2}", sitio):  # duas datas em "Sim (...)": não é sítio
        return None
    d = {"nome": m["nome"], "sitio": sitio, "inicio": m["inicio"] or m["inicio_ret"], "fim": m["fim"]}
    d = {k: (v if k in ("nome", "sitio") else _aa(v)) for k, v in d.items() if v}
    if m["troca"]:
        d["troca"] = {"nome": m["troca"], "data": _aa(m["data_troca"])}
    return d


def _nomes(txt):
    """["Tazocin", "Azitromicina"] de "Tazocin + Azitromicina", ou None se há mais que nomes (dose, via, "Sim")."""
    nomes = [n.strip() for n in re.split(r"\s*[+,]\s*|\s+e\s+", txt.strip().rstrip("."))]
    if any(not n or re.search(r"[\d()|:;=>?]", n) or tem_dose(n) or re.match(r"(sim|nao|nega)\b", _norm(n))
           for n in nomes):
        return None
    return nomes


def _cursos(txt, forma, separa=_nomes):
    """[(nome, datas)] de "A + B (<datas>) + C (<datas>)"; None se algum pedaço foge da forma."""
    cursos, pos = [], 0
    while pos < len(txt):
        m = CURSO.match(txt, pos)
        datas = m and forma.match(m.group(2).strip())
        nomes = datas and separa(m.group(1))
        if not nomes:
            return None
        cursos += [(n, [_aa(d) for d in datas.groups() if d]) for n in nomes]
        pos = m.end()
    return cursos or None


def _previos(txt):
    """Os cursos encerrados de "A (<início> a <fim>) // B (<dia> Apenas)", ou None."""
    cursos = _cursos(txt, ENCERRADO)
    previos = [{"nome": n, "inicio": d[0], "fim": d[-1]} for n, d in cursos or ()]
    for curso in previos:
        if len(curso["inicio"]) == 5:
            inicio = motor.ler_data(curso["inicio"], motor.ler_data(curso["fim"]))
            if not inicio:
                return None
            curso["inicio"] = f"{inicio:%d/%m/%y}"
    return previos or None


def _ler_item_do_uso(chave, valor):
    """O valor do item no contrato, ou None se a linha está em outra forma."""
    base = _norm(valor).rstrip(" .")
    if chave in ("npt", "tne"):
        return {"nao": False, "sim": True}.get(base)
    if base == "nao":
        return []
    if chave in ("dva", "sedacao"):
        return _nomes(valor)
    if chave == "antibioticos":
        cursos = _cursos(re.sub(r"^sim\s*[-–—.]\s*", "", valor, flags=re.I), EM_USO)
        return cursos and [{"nome": n, "inicio": d[0]} for n, d in cursos]
    if chave == "antibioticos_previos":
        return _previos(valor)
    cursos = _cursos(valor, SO_A_DATA, lambda item: [item])
    return cursos and [{"item": n, "data": d[0]} for n, d in cursos]


def _ler_uso(linha, dados, avisar):
    """Põe cada item da linha em dados["uso"]; o que está em outra forma vai para uso_nao_lido, com aviso. Devolve
    {item: valor} do que a linha diz, ou None se sobrou item sem ler."""
    lidos, inteira = {}, True
    cortes = [0] + [x for m in SEPARA_ITENS.finditer(_norm(linha)) for x in m.span()] + [len(linha)]
    for ini, fim in zip(cortes[::2], cortes[1::2]):
        item = linha[ini:fim].strip()
        if not item:  # a barra na frente da linha: "|=> Prévios: ..."
            continue
        m = ROTULO_DO_USO.match(_norm(item))
        chave = m and m.lastgroup
        valor = item[m.end():] if m else ""
        novos = {chave: _ler_item_do_uso(chave, valor)} if m else {None: None}
        # "Antibióticos: A (<período>) // B (<período>)": só a lista com "//" é de cursos encerrados
        so_previos = chave == "antibioticos" and "//" in valor and not re.search(r"\bem uso\b", valor, re.I)
        if so_previos and novos[chave] is None:
            novos = {"antibioticos": [], "antibioticos_previos": _previos(valor)}
        if None in novos.values() or set(novos) & set(dados["uso"]):
            dados["uso_nao_lido"].append(item)
            avisar(f"linha do Uso fora da forma, passar para `uso` na mão: '{item}'")
            inteira = False
        else:
            dados["uso"].update(novos)
            lidos.update(novos)
    return lidos if inteira else None


def _em_outra_forma(escritas, dados):
    """As `linhas_da_fonte`: das (linha, o que ela diz), as que o motor escreveria de outro jeito com o mesmo valor."""
    fora = []
    for linha, campos in escritas:
        do_uso = not set(campos) & {"peso_kg", "altura_cm", "alergia"}
        em_duas_linhas = len(campos) == 1 and set(campos) < {"peso_kg", "altura_cm"} <= set(dados)  # o motor junta as duas
        valores = dados["uso"] if do_uso else dados
        so_o_antibiotico = bool(campos.get("antibioticos")) and len(campos) == 1  # a forma é a do motor, com o D
        if so_o_antibiotico or any(valores.get(c) != v for c, v in campos.items()):  # valor que outra linha mudou
            continue
        do_motor = motor.fixos.uso({"uso": campos}, None) if do_uso else motor.fixos.antecedentes(campos)
        if em_duas_linhas or [motor.fixos.sem_tipografia(x) for x in do_motor] != [motor.fixos.sem_tipografia(linha)]:
            fora.append({"linha": linha, "campos": copy.deepcopy(campos)})
    return fora


def _ler_abertura(linha, dados, avisar):
    """Lê "Paciente de <idade> anos, em <N>º dia de <internação> por quadro de:"; True se a linha é a abertura."""
    m = ABERTURA.match(linha)
    if not m:
        if not (linha.startswith("Paciente") and linha.endswith(":")):
            return False
        avisar(f"abertura fora da forma: '{linha}'")
        return True
    internacao = re.sub(r"^em\b", "internação em", m["internacao"].strip())  # "em 3º dia em UTI"
    antes = re.sub(r"^\s*(?:de|com)?\s*(?:\d+|\?)\s*anos?\b", "", m["antes"], flags=re.I).strip(" ,")
    if antes or re.search(r"\d{2}/\d{2}", internacao):
        avisar(f"a abertura traz mais que idade, dia e internação: '{linha}'")
    conector = "" if _norm(m["conector"]) == "por quadro de" else f" {m['conector']}"
    if not re.search(r"\d{2}/\d{2}", internacao) and _norm(internacao) + conector != "internacao em uti":
        dados["internacao"] = internacao + conector
    if dados["documento"] == "evolução":  # na nota de admissão, vale a data do título
        dia = _data(dados["data"])
        if not m["dia"].isdigit() or not 1 <= int(m["dia"]) <= 3650:
            avisar(f"dia de UTI ilegível na abertura, escrever `admissao_uti` na mão: '{linha}'")
        elif dia:
            dados["admissao_uti"] = f"{dia - timedelta(days=int(m['dia']) - 1):%d/%m/%Y}"
    if m["resto"]:
        dados["problemas"].append(NUMERO_DA_LISTA.sub("", m["resto"]))
    return True


def _nome(cabecalho, inicio):
    """O nome escrito no cabeçalho do leito, em qualquer ponto depois do número; "" se não houver."""
    resto = cabecalho[ANTES_DO_NOME.match(cabecalho, inicio).end():]
    nome = FIM_DO_NOME.split(resto, maxsplit=1)[0].strip()
    return nome if any(c.isalpha() for c in nome) else ""


def _a_mais(txt):
    """O texto do cabeçalho ou do título, sem o nome, traz mais que idade, unidade, dia, data, turno e iniciais?"""
    txt = re.sub(r"\b(?:[A-ZÀ-Ú]\.\s?)+|\b(?:evolu[cç][aã]o|admiss[aã]o|m[eé]dica|adulto|diurna|noturna)\b|\?", " ", txt,
                 flags=re.I)
    return ANTES_DO_NOME.match(txt).end() < len(txt)


def linhas_do_arquivo(caminho):
    caminho = Path(caminho)
    if caminho.suffix.lower() == ".docx":
        from docx import Document
        doc = Document(str(caminho))
        return [l for p in doc.paragraphs for l in p.text.split("\n")]  # Shift+Enter é linha nova
    try:
        return caminho.read_text(encoding="utf-8-sig").splitlines()  # -sig: tira o BOM do Bloco de Notas
    except UnicodeDecodeError:  # .txt salvo no Windows como ANSI
        return caminho.read_text(encoding="cp1252").splitlines()


def _secao_da_linha(linha, secao, documento):
    """(seção que a linha abre, o que da linha já é conteúdo) ou (None, linha) se ela não abre seção."""
    base, titulo = _norm(linha), _titulo(linha)
    if CONTROLES.match(base):
        return "fora", ""
    if titulo and titulo != "outra":
        if titulo == "laboratorio_anterior" and secao == "exames_complementares":
            return None, linha  # laboratório da admissão: título de grupo
        # "Exames Externos:" dentro dos Exames Complementares é título de grupo e fica; sozinho, abre o bloco e fica
        return titulo, linha if titulo == "exames_complementares" and "complementares" not in base else ""
    if secao in ("dispositivos", "uso", "exames_complementares") and SINAIS_VITAIS.match(base):
        return "fora", linha  # sem ":" no fim, ou o bloco numa linha só. No texto livre pode ser a história
    if secao in BLOCOS_FIXOS + ("fora",):
        m = re.match(r"(dispositivos|exames complementares)\s*:\s*(?=\S)", base)
        if m:
            return m.group(1).replace(" ", "_"), linha[m.end():]
    if secao in TEXTO_LIVRE and ADMISSAO.match(base):  # nos Exames Complementares, "Admissão: Hb 10" é exame
        return ("chegada" if documento == "admissão" else "historia"), linha
    if secao in BLOCOS_FIXOS + ("fora",):
        for chave, rx in ROTULOS.items():
            m = rx.match(base)
            if m:
                rotulo = chave == "alergia" and ALERGIA_SEM_AGENTE.match(base)
                return chave, linha[rotulo.end():].strip() if rotulo else linha
    return None, linha


def _muda_a_cada_plantao(titulo, origem, documento, passou_do_texto):
    """A seção aberta por este título, vindo do bloco `origem`, é das que o leitor larga sem aviso?"""
    base = _norm(titulo)
    if SINAIS_VITAIS.match(base):
        if "admissao" in base:
            return documento == "admissão"
        certo = "balanco" in base
    elif documento == "admissão" or not (SECAO_DO_DIA.match(base) or CONTROLES.match(base)):
        return False
    else:
        certo = bool(EVENTOS_COM_JANELA.search(base))
    # "Evolução:" ou "Sinais vitais:" na história é subtítulo dela; logo depois de outro bloco fixo, só com a janela
    return certo or (passou_do_texto and origem not in TEXTO_LIVRE
                     and (origem not in BLOCOS_FIXOS or bool(re.search(r"\d", base))))


def titulo_antigo(linha):
    """A linha é título de uma seção do dia como ele escrevia antes de "Evolução / Eventos <janela>:"?"""
    base = _norm(linha)
    return bool(CONTROLES.match(base) or _titulo(linha) == "fora" and SECAO_DO_DIA.match(base)
                and not base.startswith("evolucao / eventos"))


def _comeca_outra_secao(linha):
    """Dentro do que se larga, a linha é título ou rótulo de outra seção ("Exame físico", "Condutas: dieta")?"""
    base = _norm(linha)
    cabeca = re.split(r"\s*:(?!\d)", base, maxsplit=1)[0]
    return bool(ROTULO_DO_LABORATORIO.match(base)
                or any(rx.match(cabeca) for secao, rx in SECOES.items() if secao != "fora"))


def _ler_leito(linhas, dados, avisar):
    """Preenche `dados` com as linhas de um leito (sem o cabeçalho). Devolve as linhas largadas sem aviso."""
    secao, branco, com_o_retrato = "cabecalho", False, []
    # cada linha (ou pedaço dela) entra aqui sem destino; a que chega ao fim sem ele vira aviso
    lidas = []  # [texto, destino]
    pesos_no_fim_da_linha, pesos_do_dia = [], []  # índices em `lidas`, para a ordem dos antecedentes
    conservadas, conservar = [], False  # as de `a_largar` que vêm embaixo de um título antigo
    a_largar = []  # as de `lidas` que mudam a cada plantão; bloco fixo que abre depois mostra que era cedo para largar
    largar, origem, tem_retrato = False, None, False
    da_historia = False  # as de `a_largar` vêm logo depois do texto livre
    passou_do_texto = False  # já abriu Dispositivos, Uso ou Exames Complementares
    lista_numerada = False  # já apareceu problema com o número escrito
    passou_dos_fixos = False  # já abriu Dispositivos ou Uso, que vêm antes de todo bloco do dia
    titulo_da_alergia = None
    lista_de_alergias = False  # "Alergias:" sozinho na linha: as linhas de baixo são os itens
    escritas = []  # (linha, o que ela diz) de peso, alergias e uso, para `linhas_da_fonte`
    fila = deque((x, False) for x in linhas)

    def destinar(destino):
        lidas[-1][1] = destino

    def guardar(bloco, item):
        dados[bloco].append(item)
        destinar(bloco)

    while fila:
        linha, resto_do_peso = fila.popleft()
        linha = linha.strip()
        if not linha or RISCO.fullmatch(linha):
            branco = True
            continue
        lidas.append([linha, None])
        if resto_do_peso:  # texto livre depois do peso: fica no bloco de texto corrente; nos outros, nos antecedentes
            guardar(secao if secao in ("historia", "muc") else "antecedentes", linha)
            continue
        depois_do_branco, branco = branco, False
        if secao == "cabecalho":
            m = TITULO_DO_DOCUMENTO.search(linha)
            if m:
                dia = _data(linha) or _data(dados["data"])  # sem data no título, a que quem chama deu
                dados["documento"] = "admissão" if m.group(1) else "evolução"
                if dia:
                    dados["data"] = f"{dia:%d/%m/%y}"
                    if m.group(1):
                        dados["admissao_uti"] = f"{dia:%d/%m/%Y}"
                if not _a_mais(linha):
                    destinar("documento")
                continue
            if _ler_abertura(linha, dados, avisar):
                destinar("internacao")
                secao = "problemas"
                continue
        if secao in BLOCOS_FIXOS + ("fora",):
            m = LINHA_DO_PESO.search(_norm(linha))
            if m:
                medidas, *rotuladas = _separar_rotulos(linha[m.start(1):])
                lido, resto = _ler_peso(medidas)
                if _tem_rotulo(_norm(resto)):  # sem separador: "Peso: 70 kg Alergias: Dipirona"
                    rotuladas.insert(0, resto)
                    resto = ""
                livre = SO_DA_MEDIDA.sub("", resto) and not LINHA_DO_PESO.search(_norm(resto)) and secao != "fora"
                if resto and not livre:
                    avisar(f"linha do peso com texto que não foi lido: '{resto}'")
                foram = ([resto] if livre else []) + rotuladas
                if foram:
                    avisar("linha do peso com mais texto, conferir o bloco em que ficou: "
                           + "; ".join(f"'{x}'" for x in foram))
                fila.extendleft((x, bool(livre) and i == 0) for i, x in reversed(list(enumerate(foram))))
                for campo, v in lido.items():
                    if dados.get(campo, v) != v:
                        avisar(f"{campo} aparece como {dados[campo]} e como {v}; ficou o segundo")
                    dados[campo] = v
                if lido or resto or rotuladas:
                    destinar("peso_kg")
                    if secao == "fora":
                        pesos_do_dia.append(len(lidas) - 1)
                if lido and not resto and secao != "fora" and "(" not in medidas and not PESO_CALCULADO.search(medidas):
                    escritas.append((medidas, lido))
                branco = depois_do_branco or secao != "fora"  # o peso fecha o texto e a lista que vêm antes dele
                linha = linha[:m.start()].strip()
                if not linha:
                    continue
                pesos_no_fim_da_linha.append(len(lidas) - 1)  # "AP: HAS | Altura: 172 cm": o peso foi lido primeiro
                lidas.append([linha, None])
            m = PESO_EM_OUTRA_FORMA.search(_norm(linha))
            if m:
                medida, *rotuladas = _separar_rotulos(linha[m.start(1):])
                if rotuladas:  # "Peso habitual: 80 kg | Alergias: Dipirona"
                    linha = linha[:m.start(1)] + medida
                    fila.extendleft((x, False) for x in reversed(rotuladas))
                avisar(f"peso ou altura em outra forma, não foi para peso_kg nem altura_cm: '{linha}'")
                destinar("aviso")
                if m.start() == 0 and secao in ("problemas", "alergia"):
                    guardar("antecedentes", linha)
                    branco = True  # fecha a lista, como a linha do peso
                    continue
        titulo = linha
        nova, linha = _secao_da_linha(linha, secao, dados["documento"])
        if nova in ("dispositivos", "uso") and not passou_dos_fixos:
            passou_dos_fixos = True
            for bloco in BLOCOS_DO_DIA:
                if dados[bloco]:  # "Condutas:" no meio da HMA: o resto da história foi para o plano
                    avisar(f"{bloco} abriu antes de '{titulo}', conferir se é história, peso ou alergia: "
                           f"de '{dados[bloco][0]}' até '{dados[bloco][-1]}'")
        if nova:
            if nova == "fora":
                if secao != "fora":
                    origem = secao
                largar = _muda_a_cada_plantao(titulo, origem, dados["documento"], passou_do_texto)
                if largar:
                    # o Word do motor sem Dispositivos vai do peso e das alergias direto para os sinais vitais
                    seguem_as_alergias = origem in ("cabecalho", "alergia") and SINAIS_VITAIS.match(_norm(titulo))
                    da_historia = da_historia or origem in TEXTO_LIVRE and not seguem_as_alergias
                    origem = "fora"
                    conservar = titulo_antigo(titulo)
            else:
                # "Laboratório 30/12 com potássio 6,8:" diz mais que o título: fica sem destino
                so_titulo = not linha and not (nova == "laboratorio_anterior" and LABORATORIO_COM_TEXTO.match(titulo))
                destinar("título" if so_titulo else None)
                passou_do_texto = passou_do_texto or nova in ("dispositivos", "uso", "exames_complementares")
                # na admissão os Exames Complementares vêm depois dos sinais vitais
                if nova in BLOCOS_FIXOS and (nova, dados["documento"]) != ("exames_complementares", "admissão"):
                    a_largar.clear()
            secao, depois_do_branco = nova, False
            titulo_da_alergia = titulo if nova == "alergia" else titulo_da_alergia
            lista_de_alergias = nova == "alergia" and titulo.endswith(":") and "alergia" not in dados
            if not linha:
                if largar and nova == "fora":
                    a_largar.append(lidas[-1])
                    if conservar:
                        conservadas.append(lidas[-1])
                continue
        if secao == "problemas":
            # o Word do motor não tem linha em branco entre os blocos: ali, o fim da lista numerada é a linha sem número,
            # salvo se a seguinte volta à lista
            na_lista = NUMERO_DA_LISTA.match(linha)
            seguinte = next((x.strip() for x, _ in fila if x.strip()), "")
            saiu_da_lista = depois_do_branco or (lista_numerada and not MARCADOR.match(linha)
                                                 and not re.match(r"=>|\d{1,2}\s*[.)–-]", seguinte))
            if saiu_da_lista and dados["problemas"] and not na_lista and not linha.startswith("=>"):
                avisar(f"texto sem rótulo depois dos problemas; ficou na história: '{linha}'")
                secao = "historia"
            else:
                lista_numerada = lista_numerada or bool(na_lista)
                linha = NUMERO_DA_LISTA.sub("", linha)
        elif secao == "chegada":
            if not depois_do_branco:
                if not nova:
                    com_o_retrato.append(linha)
                    destinar("aviso")
                elif not tem_retrato and RETRATO_DA_CHEGADA.match(_norm(linha)):
                    tem_retrato = True
                    destinar("largada")
                continue
            avisar(f"texto sem rótulo depois do retrato da chegada; ficou na história: '{linha}'")
            secao = "historia"
        elif secao == "alergia":
            if nova and "alergia" not in dados:
                if not ALERGIA_SEM_AGENTE.match(_norm(titulo)):
                    avisar(f"o rótulo da alergia traz mais que o rótulo; a linha ficou inteira, conferir: '{linha}'")
                dados["alergia"] = linha
                escritas.append((titulo, {"alergia": linha}))
                destinar("alergia")
                continue
            if _titulo(linha) or ("alergia" in dados and depois_do_branco):
                lista_de_alergias = False
            if lista_de_alergias:
                # "; ", e não " | ": é como a checagem de alergia separa "Nega outras" do que o paciente tem
                ja_lido = dados.get("alergia", "")
                separador = " " if ja_lido.endswith(":") else "; "  # "Alergia a dipirona:" e, embaixo, a reação
                dados["alergia"] = separador.join(x for x in (ja_lido, MARCADOR.sub("", linha).rstrip(" ;,")) if x)
                destinar("alergia")
                continue
            avisar(f"texto depois das alergias; ficou nos antecedentes: '{linha}'")
            guardar("antecedentes", linha)
            continue
        if secao == "cabecalho":
            pass  # sem destino: vira aviso no fim
        elif secao == "uso":
            lidos = _ler_uso(linha, dados, avisar)
            if lidos:
                escritas.append((linha, lidos))
            destinar("uso")
        elif secao == "dispositivos":
            # "DISPOSITIVOS: <um>; <outro>", na linha do rótulo
            for item in filter(None, re.split(r"\s*;\s*", linha)) if nova else [linha]:
                d = _ler_dispositivo(item)
                if d and d.get("fim") and _norm(motor.fixos.sem_tipografia(item)) != \
                        _norm(motor.fixos.sem_tipografia(motor.fixos.dispositivos({"dispositivos": [d]})[0])):
                    d = None  # o motor escreveria o período de outro jeito: a linha fica como está
                if d is None and not RETIRADO.match(item) and not re.match(r"(- )?outros?\b", _norm(item)):
                    avisar(f"dispositivo fora da forma, ficou como texto: '{item}'")
                guardar("dispositivos", d or item)
        elif secao == "fora":
            if nova:
                avisar(f"sinais vitais sem ':' no fim do título; daqui até o próximo título não foi lido: '{linha}'")
                destinar("aviso")
            # sem a linha em branco, título desconhecido é item do bloco ("Infusões:"); o de outra seção nunca é
            elif depois_do_branco and _titulo(linha) or _comeca_outra_secao(linha):
                largar = False  # daqui até o próximo título, as linhas ficam sem destino
            if largar:
                a_largar.append(lidas[-1])
                if conservar:
                    conservadas.append(lidas[-1])
        else:
            if secao == "laboratorio_anterior" and CONTA_DO_MOTOR.match(linha):
                destinar("largada")
                continue
            if secao in ("exame_fisico", "laboratorio_anterior") and _titulo(linha):
                avisar(f"título não reconhecido, ficou como texto em {secao}: '{linha}'")
            guardar(secao, linha)
    destinos = [x[1] for x in lidas]
    for i in pesos_do_dia:
        destinos[i] = None
    for i in pesos_no_fim_da_linha:
        destinos[i:i + 2] = destinos[i + 1], destinos[i]
    ordem = [d for d in dict.fromkeys(destinos) if d in motor.fixos.ORDEM_ANTECEDENTES]
    if ordem != [b for b in motor.fixos.ORDEM_ANTECEDENTES if b in ordem]:
        dados["ordem_antecedentes"] = ordem
    da_fonte = _em_outra_forma(escritas, dados)
    if da_fonte:
        dados["linhas_da_fonte"] = da_fonte
    # sem Dispositivos nem Uso, nada mostra que a história tinha acabado: o que se largou dela fica sem destino
    for lida in a_largar if passou_dos_fixos or not da_historia else ():
        lida[1] = lida[1] or "largada"
    dados.update({"texto_conservado": [x for x, destino in conservadas if destino == "largada"]} if conservadas else {})
    for lida in conservadas:
        lida[1] = lida[1] and "texto_conservado"
    for sem_destino, trecho in groupby(lidas, key=lambda x: x[1] is None):
        if sem_destino:
            avisar("não entrou em bloco nenhum, conferir: " + "; ".join(f"'{x}'" for x, _ in trecho))
    vazio = "" if dados["laboratorio_anterior"] else \
        "; laboratorio_anterior ficou vazio, passar na mão se for o do dia anterior"
    for linha in dados["exames_complementares"]:
        if _titulo(linha) == "laboratorio_anterior":
            avisar(f"laboratório dentro dos Exames Complementares, ficou nesse bloco: '{linha}'{vazio}")
    for bloco in BLOCOS_DO_DIA:
        rotuladas = [x for x in dados[bloco] if _rotulo_no_bloco_do_dia(x, bloco)]
        if rotuladas:
            avisar(f"rótulo de bloco fixo dentro de {bloco}, passar para o bloco dele na mão: "
                   + "; ".join(f"'{x}'" for x in rotuladas))
    if titulo_da_alergia and "alergia" not in dados:
        avisar(f"alergia sem texto na evolução anterior, preencher `alergia`: '{titulo_da_alergia}'")
    if "alergia" not in dados:
        for linha in dados["historia"] + dados["antecedentes"] + dados["muc"]:
            if re.search(r"\balergi", _norm(linha)):
                avisar(f"alergia no meio de outra linha, passar para `alergia` na mão: '{linha}'")
    if com_o_retrato:
        avisar("saiu junto com o retrato da chegada, conferir se é história: "
               + "; ".join(f"'{x}'" for x in com_o_retrato))
    return [x for x, destino in lidas if destino == "largada"]


def cabecalhos(linhas):
    """([(índice da linha, leito com 2 dígitos, onde o número acaba)] dos cabeçalhos de leito, avisos)."""
    avisos = []
    # a seção corrente só importa para "1 - HAS" na lista de problemas
    inicios, secao = [], None
    for i, linha in enumerate(linhas):
        achado = _leito(linhas, i, secao)
        if achado:
            inicios.append((i, *achado))
            secao = None
            continue
        seguinte = _linha_seguinte(linhas, i)
        if LEITO_UM_DIGITO.match(linha) and TITULO_DO_DOCUMENTO.search(seguinte):
            onde = f"L{inicios[-1][1]}: " if inicios else ""
            avisos.append(f"{onde}linha com cara de leito antes de '{seguinte}' não abriu leito, conferir: "
                          f"'{linha.strip()}'")
        if ABERTURA.match(linha.strip()):
            secao = "problemas"
        elif linha.strip() and not re.match(r"\s*(=>|\d{1,2}\s*[.)–-])", linha):
            secao = None
    return inicios, avisos


def ler(linhas, data="?"):
    """({leito: blocos (ver o topo do arquivo)}, avisos). `data` ("dd/mm/aa") vale para o documento que não traz a dele.
    Os campos que a fonte não traz: listas vazias, `uso` sem o item, e internacao, admissao_uti, alergia, peso_kg,
    altura_cm, ordem_antecedentes, linhas_da_fonte e texto_conservado fora do dict."""
    linhas = [unicodedata.normalize("NFC", x) for x in linhas]  # _norm não muda o comprimento da linha
    leitos = {}
    inicios, avisos = cabecalhos(linhas)
    antes = [x.strip() for x in linhas[:inicios[0][0] if inicios else None] if x.strip()]
    if antes:
        avisos.append("antes do primeiro leito, não foi lido: " + "; ".join(f"'{x}'" for x in antes))
    ficaram = {}  # as linhas de cada leito que não foram largadas de propósito
    for (i, n, fim_do_numero), seguinte in zip(inicios, [x[0] for x in inicios[1:]] + [len(linhas)]):
        do_leito = [x.strip() for x in linhas[i + 1:seguinte] if x.strip()]
        if n in leitos:
            so_na_primeira = [x for x in ficaram[n] if x not in do_leito]
            avisos.append(f"L{n}: aparece duas vezes na evolução anterior; ficou a última"
                          + ("; só na primeira: " + "; ".join(f"'{x}'" for x in so_na_primeira) if so_na_primeira else ""))
        dia = _data(linhas[i])
        leitos[n] = dados = {"nome": _nome(linhas[i], fim_do_numero), "documento": "evolução",
                             "data": f"{dia:%d/%m/%y}" if dia else data, **{k: [] for k in LISTAS}, "uso": {}}
        if _a_mais(linhas[i][fim_do_numero:].replace(dados["nome"], "", 1)):
            avisos.append(f"L{n}: o cabeçalho traz mais que o nome, conferir: '{linhas[i].strip()}'")
        largadas = _ler_leito(linhas[i + 1:seguinte], dados, lambda txt, n=n: avisos.append(f"L{n}: {txt}"))
        ficaram[n] = [x for x in do_leito if x not in largadas]
    for n, dados in leitos.items():
        if dados["data"] == "?":
            avisos.append(f"L{n}: sem a data do documento anterior")
        if not dados["exame_fisico"]:
            avisos.append(f"L{n}: exame físico da evolução anterior não reconhecido — copiar na mão")
        if not dados["plano_anterior"]:
            avisos.append(f"L{n}: plano da evolução anterior não reconhecido — o alerta de suspensos não roda")
    if not leitos:
        avisos.append("nenhum leito reconhecido na evolução anterior (cabeçalho 'LEITO XX' ou 'XX - NOME')")
    return leitos, avisos


def para_o_contrato(lido):
    """Os campos do leito no JSON do plantão (gerador/schema-plantao.md) com o que `ler` devolveu de um leito. Ficam de
    fora `uso_nao_lido`, que se passa na mão, `texto_conservado`, e o laboratório e a impressão de ontem, que são base
    dos de hoje."""
    leito = {campo: copy.deepcopy(lido[campo]) for campo in NO_CONTRATO if campo in lido}
    leito["fontes"] = {"blocos_fixos": {"documento": lido["documento"], "data": lido["data"]}}
    return leito


def main():
    leitos, avisos = ler(linhas_do_arquivo(sys.argv[1]))
    print(json.dumps({"leitos": leitos, "avisos": avisos}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
