#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validar.py — a fronteira do pipeline: confere o JSON do plantão ANTES de gerar. Primeiro a estrutura (contrato.py:
campo que falta, tipo trocado, chave desconhecida, data fora da forma); com ela certa, o conteúdo, abaixo.

Erros (o gerar_docx.py não gera):
  - estrutura fora do contrato versão 2 (`meta.contrato`): o conteúdo só é conferido depois;
  - bloco Dispositivos sem um dos cinco de base; início sem o ano em dispositivo que não foi retirado;
  - `meta.data` que não existe no calendário;
  - nome em `uso` com dose, via ou intervalo, ou "Não" no lugar da lista vazia;
  - linha de peso ou de alergia dentro da história, dos antecedentes ou da MUC;
  - sigla com a grafia errada (SIGLAS);
  - linha de gasometria fora da forma "Gaso <arterial|venosa> (<dd/mm hh:mm>): …" (sem o tipo é aviso);
  - alergia diferente entre o leito e o bloco `ficha` (a ficha imprimiria a errada); sem HD no leito e na ficha;
  - item de balanço fora do dicionário do motor (CANON): sairia fora da conta e o BH ficaria errado;
  - bomba sem diluição, fora da tabela ou repetida à mão;
  - "(revisar)" em qualquer texto que vai para o bloco ou para a ficha (`avisos` e `alertas` podem).
Avisos (vão para o "Conferir"):
  - "?" em texto livre, colado a número ("1?00 mg") ou no D do ATB ("D?"), no cabeçalho e nas datas dos blocos fixos;
  - droga vasoativa ou sedação em bomba e fora do Uso, ou o contrário; droga da tabela de bombas no balanço e fora de
    `infusoes_continuas`; laboratório, exame físico, impressão ou plano vazio;
  - antibiótico só no Uso ou só na linha ATB da ficha;
  - exame complementar sem data; PROFILAXIA com item que não é TEV/LAMG; item ACM fora do bloco ACM;
  - hipóteses ou dispositivos diferentes entre leito e ficha; número do lab da ficha que não está em `laboratorio`;
  - " | " na dieta, no suporte de O2 ou em `outros_balanco`: esse texto fica só na evolução;
  - suporte de O2 com história (data, saída ou volta do tubo): o campo leva só o suporte atual com os parâmetros;
  - suporte de O2 com plano ou negação de tubo ("se piora, IOT", "não necessita de IOT"): o plano vai no Plano;
  - setas na Impressão; plano que não termina em Profilaxias; menos itens de plano que problemas na Impressão;
  - pendências fora de 3 a 7; mais de 3 alertas.

Uso: python3 gerador/validar.py plantao.json   (o gerar_docx.py chama validar() sozinho)
"""
import re
import sys
import unicodedata

import contrato
import evolucao_anterior
import motor
from motor import bic

# 22/11/2026: a ficha-cola leva TODOS os itens da prescrição, um por linha (pele, colírio, tópicos e sintomáticos
# também). A regra de 11/10/2026 que tirava esses itens acabou. ACM = a critério médico = a princípio suspenso: vai no
# bloco ACM (coluna 3 da ficha), não misturado nos sistemas.
ACM_NO_ITEM = re.compile(r"\bACM\b|a crit[ée]rio m[ée]dico", re.I)
# 02/11/2026: em TNE, a água pela sonda vai na linha DIETA da ficha (volume e frequência). Tirá-la foi erro.
TNE = re.compile(r"\b(SNE|SNG|SOG|GTT|GTM|TNE|enteral|sonda)\b", re.I)
AGUA = re.compile(r"\b[áa]gua\b", re.I)

# PROFILAXIA na ficha = só TEV e LAMG (docs/formato-entrega.md).
PROFILAXIA_TEV_LAMG = re.compile(
    r"enoxa|\bhbpm\b|clexane|heparina|\bhnf\b|fondaparinux|arixtra|dalteparina|fragmin|compress[ãa]o pneum|"
    r"\bcpi\b|meia|pantopra|pantozol|omepra|esomepra|nexium|lansopra|ranitidina|famotidina|sucralfato|\bibp\b|"
    r"\btev\b|\blamg\b", re.I)
SETAS = re.compile(r"[↑↓→]|(?<![<>=!])=(?![=>])")
DUVIDA = re.compile(r"(?<![\w])\?(?![\w])|\d\?|\?\d|\bD\?")  # "?" sozinho, colado a número, ou "D?"
# Linha Gaso: o rótulo leva o tipo, a data e a hora da coleta; o que o laudo não traz sai "?" (labs.py, montar_resposta.js)
# Toda linha que começa com "gaso" é gasometria, como no motor: "GasoA", "GasoV", "Gasometria"; e com marcador, "- Gaso"
GASO_LINHA = re.compile(r"(?i)\s*(?:[-–—•]\s*)?gaso")
GASO_FORMA = re.compile(r"Gaso (?:(arterial|venosa) )?\((?:\d{2}/\d{2} (?:\d{2}:\d{2}|\?)|\?)\): ")

# Os cinco dispositivos de base da evolução: (como o erro chama, forma do nome)
DISPOSITIVOS_DE_BASE = (("IOT", r"IOT"), ("CVC", r"CVC"), ("Cateter arterial", r"cateter arterial"), ("SVD", r"SVD"),
                        ("SNE, SNG ou SNE/SNG", r"SNE/SNG|SNE|SNG"))
# dose, via ou intervalo dentro de um nome do Uso
DOSE = re.compile(r"\d\s*(?:mg|mcg|µg|ug|g|gr|gramas?|ml|ui|u|meq|gts?)\b|\b\d{1,2}(?:/|\s+em\s+)\d{1,2}\s*h"
                  r"|\b(?:a\s+cada|q)\s*\d{1,2}\s*h|\b\d+\s*(?:x|vez(?:es)?)\s*(?:/|ao|por)\s*dia"
                  r"|\b(?:EV|IV|VO|SC|IM)\b", re.I)
NAO_USA = re.compile(r"\W*n[ãa]o\b", re.I)  # "Não", "Não (desligada às 08 h)" num item do Uso
# linha do peso ou da alergia, no começo ou depois de "|" ou "//" (texto sem acento e minúsculo). O peso aceita o
# qualificador do leitor ("estimado", "(aprox.)"): "Peso habitual: …" é história. Na alergia, o que vier antes dos
# dois-pontos, na mesma frase, é do rótulo ("medicamentosas", "a dipirona"); o ponto só passa como abreviatura: depois
# de "med", logo antes dos dois-pontos ou dentro de parênteses
ROTULO_DO_PESO = re.compile(r"(?:^|\||//)\s*(?:[-–•]\s*)?(?:composicao corporal|peso|altura)"
                            rf"{evolucao_anterior.QUALIFICADOR}\s*:")
ROTULO_DA_ALERGIA = re.compile(r"(?:^|\||//)\s*(?:[-–•]\s*)?alergias?\b"
                               r"(?:(?!//)(?:[^:|.;]|(?<=\bmed)\.|\.(?=\s*:|[^():|;]*\)))){0,60}:")
# Siglas com a grafia conferida. Só as de 5 letras ou mais: nas curtas, uma letra de diferença é outra sigla (TEV, TEP)
SIGLAS = ("KDIGO", "APACHE", "NIHSS", "RIFLE")
PALAVRAS_PARECIDAS = {"digo", "apaches", "rifles"}  # português a uma letra de uma sigla
EXAME_COM_DATA = re.compile(r"\([^)]*\b\d{1,2}/\d{1,2}\b[^)]*\)|\(\s*\?\s*\)")

# história no `sup_o2`: data, saída, volta ou tempo de um suporte. Lido sem acento e em minúsculas; a página de extração
# usa o mesmo texto das três expressões (tests/test_pagina.py compara)
HISTORIA_DO_SUPORTE = re.compile(
    r"\b(?:0[1-9]|[12]\d|3[01])/(?:0[1-9]|1[0-2])\b|\b(?:hoje|ontem|anteontem|agora)\b|\b\d+ dias?\b"
    r"|\b(?:auto-?)?extub\w+|\bdecanul\w+|\bre[ -]?(?:[it]ot|[ie]ntub\w+)\b|\b[ie]ntub(?:ar|ou|amos|aram|ei|acao)\b"
    r"|\bnov[oa] (?:[it]ot|tubo)\b|\b(?:saiu|retirad[oa]|desmamad[oa]|desconectad[oa]) d[aeo]\b"
    r"|\b(?:voltou|retornou|evoluiu|passou|precisou|necessitou|piorou|falhou|falha|suspens[oa])\b"
    r"|\b(?:novamente|de novo|desde|previ[oa]|apos)\b", re.A)
# o par depois do nome da ventilação ou da pressão é IPAP/EPAP, não data: "BiPAP 14/08", "PS/PEEP 10/08", "BiPAP (14/08)". Entre
# os dois cabem só outros parâmetros: em "VNI em 14/08" é data
PRESSAO_DO_SUPORTE = re.compile(
    r"\b((?:vni|vmni|bipap|cpap|ipap|epap|psv?|pc)\b(?:[ :=/+(-]|\b(?:com|de|ipap|epap|peep|psv?|pc|pressao|pressoes|fio2)\b|\b\d+ ?%)*)"
    r"\b\d\d/\d\d\b", re.A)
# plano ou negação de tubo: "se piora, IOT", "IOT, se piora", "não necessita de IOT", "possível IOT", "IOT programada". O "se"
# reflexivo é o do motor (motor/suporte.py): "se adapta bem à VM" é o suporte em uso. A condição que abre outra conduta
# ("VM, se piora, prona") ou o rodízio ("VNI, se necessário durante o dia, VM à noite") também não é plano de tubo
_TUBO = (r"(?:re[ -]?)?(?:[it]ot|[ie]ntub(?:ad[oa]|acao|ou|amos|aram|ei)|vmi?|ventilador|ventilacao mecanica(?! nao)"
         r"|tubo orotraqueal)\b")
_REFLEXIVO = (r"(?:\w+ndo|fez|mant(?:em|eve|iveram)|sent(?:e|em|iu|iram)"
              r"|(?:adapt|apresent|acopl|sincroniz|encontr|mostr|agit|comport)(?:am?|ou|aram)"
              r"|benefici(?:am?|ou|aram)(?! de\b))\b")
_SE = r"(?<!-)(?<!paciente )(?<!pcte )(?<!pct )\b(?:se|caso)"
_CONDICAO = rf"(?:{_SE}|em caso de) (?!{_REFLEXIVO}|tre\b|[^,;.]*extub)\w+"
PLANO_DO_SUPORTE = re.compile(
    r"(?:\b(?:nao (?:(?:necessit|precis|requer|tem|ha|foi|sera|esta mais|mais)\w* )?(?:(?:indicacao|necessidade) )?"
    r"|sem (?:(?:indicacao|criterios?|necessidade) )?|quase "
    r"|(?:risco|iminencia|possibilidade|previsao|criterios?|possivel|provavel|eventual) |limiar (?:(?:muito )?baixo )?"
    r"|(?:avaliar|considerar|discutir|evitar|programar) (?:a )?(?:necessidade )?"
    r"|(?:aguard\w+|(?<!\w )contra-?indicad[oa]|contra-?indicacao) (?:ao? |por )?(?!em |com ))"
    rf"|{_SE} (?!{_REFLEXIVO}|necess|precis|poss|toler)\w+(?: (?!durante|dia|noite|sono)\w+){{3,5}}, "
    rf"|{_SE}(?! {_REFLEXIVO}(?: (?!\w*[aei]r\b)\w+)* {_TUBO}) \w+(?:(?: \w+){{0,2}},?|(?: \w+){{3}}) (?:(?:ao?|n[ao]) )?)"
    rf"(?:de |em |com |para )?(?:nova )?{_TUBO}"
    rf"|\b{_TUBO}(?: {_CONDICAO}|, {_CONDICAO}(?: (?!\w*[aei]r\b)\w+){{0,4}}(?= *(?:[;.]|$))"
    r"| (?:programad|contra-?indicad|descartad)[oa]\b(?![^,;.]*extub))", re.A)

FORA_DO_BLOCO = ("avisos", "alertas")  # rodapé e chat: aqui "(revisar)" não faz mal
# faixas do app calculadoras-uti (FX e VF em docs/index.html): fora delas o app também recusa a conta
FAIXA = {"kg": (30, 250), "altura_cm": (120, 230), "ampolas": (0.1, 50), "ml": (0, 1000), "ml_h": (0, 999)}


def _textos(valor):
    """Todas as strings dentro de um valor JSON."""
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for v in valor.values():
            yield from _textos(v)
    elif isinstance(valor, list):
        for v in valor:
            yield from _textos(v)


def _sem_acento(txt):
    s = unicodedata.normalize("NFD", str(txt).lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _suporte(leito, L):
    """Aviso de história no suporte de O2 ou, sem ela, de plano ou negação de tubo, com o primeiro trecho que a mostra."""
    sup = unicodedata.normalize("NFC", leito.get("sup_o2") or "")  # uma letra por sinal: a posição serve nos dois textos
    lido = PRESSAO_DO_SUPORTE.sub(lambda p: p[1] + " " * 5, _sem_acento(sup))
    for expressao, nome, destino in (
            (HISTORIA_DO_SUPORTE, "história", "a história vai em Evolução / Eventos"),
            (PLANO_DO_SUPORTE, "plano ou negação de tubo", "o plano vai no Plano")):
        m = expressao.search(lido)
        if m:
            return [f"{L}: `sup_o2` com {nome} (\"{sup[m.start():m.end()]}\"): o campo leva só o suporte atual com os "
                    f"parâmetros; {destino}: {sup[:70]}"]
    return []


def _horas_da_folha(leito, L):
    """Erros de chave: a série por hora só tem hora da folha (ou max, min e flag)."""
    series = [(f"vitais.{nome}", s) for nome, s in (leito.get("vitais") or {}).items()]
    series += [(f"{lado}.{i['nome']}", i.get("serie")) for lado in ("ganhos", "perdas") for i in leito.get(lado) or []]
    series += [(f"infusoes_continuas.{i['droga']}.ml_h", i.get("ml_h")) for i in leito.get("infusoes_continuas") or []]
    return [f"{L}: `{onde}` com chave que não é hora da folha: {', '.join(ruins)}"
            for onde, serie in series if (ruins := motor.chaves_fora_de_hora(serie))]


# ── blocos fixos ─────────────────────────────────────────────────────────────
def _dispositivos(leito, L):
    itens = leito["dispositivos"]
    # a linha livre ("SVD - Sim. (01/01/26 - Atual)") também conta: o nome é o que vem antes do " - "
    nomes = [d["nome"].strip() if isinstance(d, dict) else re.split(r"\s+[-–—]\s", d.strip())[0] for d in itens]
    erros = [f"{L}: falta {rotulo} em `dispositivos`: os cinco de base vão sempre; ausente = só o nome, sem datas"
             for rotulo, forma in DISPOSITIVOS_DE_BASE if not any(re.fullmatch(forma, n, re.I) for n in nomes)]
    for d in itens:
        if isinstance(d, dict) and not d.get("fim") and re.fullmatch(r"\d{2}/\d{2}", d.get("inicio", "")):
            erros.append(f"{L}: `dispositivos`: {d['nome']} com início {d['inicio']} sem o ano: escreva dd/mm/aa (dd/mm "
                         "só no retirado, que leva `fim`)")
    return erros


def _uso(leito, L):
    """(erros, avisos) do bloco Uso: só nome; droga vasoativa e sedação em bomba e no Uso andam juntas."""
    uso, erros, avisos = leito["uso"], [], []
    for campo in ("dva", "sedacao", "antibioticos", "antibioticos_previos"):
        for item in uso.get(campo, []):
            nome = item["nome"] if isinstance(item, dict) else item
            if NAO_USA.match(nome):
                erros.append(f"{L}: `uso.{campo}` com \"{nome}\": sem uso = lista vazia; o motor escreve \"Não.\"")
            elif DOSE.search(nome):
                erros.append(f"{L}: `uso.{campo}` com dose, via ou intervalo (\"{nome}\"): aqui só o nome; a dose do "
                             "antibiótico vai no Plano e a da droga em bomba sai de `infusoes_continuas`")
    bombas = [d for i in leito.get("infusoes_continuas") or [] if (d := bic.achar(i["droga"]))]
    for campo, grupo, rotulo, tipo in (("dva", "DVA", "Drogas Vasoativas", "droga vasoativa"),
                                       ("sedacao", "SEDAÇÃO", "Sedação", "sedação")):
        em_bomba = [d["nome"] for d in bombas if d["grupo"] == grupo]
        if em_bomba and not uso[campo]:
            avisos.append(f"{L}: {', '.join(em_bomba)} em `infusoes_continuas` e `uso.{campo}` vazio: a evolução sai "
                          f"com \"{rotulo}: Não.\"")
        elif uso[campo] and not em_bomba:
            avisos.append(f"{L}: {', '.join(uso[campo])} em `uso.{campo}` sem {tipo} em `infusoes_continuas`: a "
                          "evolução sai sem a dose")
    return erros, avisos


def _textos_fixos(leito, L):
    """Peso e alergia têm campo próprio: dentro da história, dos antecedentes ou da MUC sairiam duas vezes."""
    erros = []
    for campo in ("historia", "antecedentes", "muc"):
        for linha in leito[campo]:
            for rotulo, nome, destino in ((ROTULO_DO_PESO, "peso ou altura", "`peso_kg` e `altura_cm`"),
                                          (ROTULO_DA_ALERGIA, "alergia", "`alergia`")):
                if rotulo.search(_sem_acento(linha)):
                    erros.append(f"{L}: `{campo}` com linha de {nome}: tire daqui e ponha em {destino}: {linha[:60]}")
    return erros


def _a_uma_letra(a, b):
    """Uma letra trocada, a mais ou a menos entre as duas palavras."""
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    curta, longa = sorted((a, b), key=len)
    return len(longa) == len(curta) + 1 and any(longa[:i] + longa[i + 1:] == curta for i in range(len(longa)))


def _siglas(leito, L):
    erros = []
    for campo, valor in leito.items():
        if campo in ("nome", "iniciais"):
            continue
        palavras = dict.fromkeys(p for txt in _textos(valor) for p in re.findall(r"[^\W\d_]+", txt))
        for palavra in palavras:
            crua = _sem_acento(palavra)
            certa = next((s for s in SIGLAS if _a_uma_letra(crua, s.lower())), None)
            if certa and crua not in PALAVRAS_PARECIDAS and crua.upper() not in SIGLAS:
                erros.append(f"{L}: \"{palavra}\" em `{campo}`: a sigla é {certa}")
    return erros


def _gasometria(leito, L):
    erros, avisos = [], []
    for linha in leito.get("laboratorio") or []:
        if not GASO_LINHA.match(linha):
            continue
        m = GASO_FORMA.match(linha)
        if not m:
            erros.append(f"{L}: linha de gasometria fora da forma \"Gaso <arterial|venosa> (<dd/mm hh:mm>): …\", com a "
                         f"data e a hora da coleta (sem hora no laudo, \"?\"): {linha[:60]}")
        elif not m.group(1):
            avisos.append(f"{L}: gasometria sem o tipo (arterial ou venosa): {linha[:60]}")
    return erros, avisos


def _datas_ilegiveis(leito, L):
    """"?" nos objetos dos blocos fixos, com o nome do item. O do início do ATB em uso é o motor que avisa."""
    avisos = []

    def ver(campo, valor, nome=""):
        if isinstance(valor, dict):
            nome = valor.get("nome") or valor.get("item") or valor.get("documento") or nome
            for chave, v in valor.items():
                if isinstance(v, str) and DUVIDA.search(v):
                    avisos.append(f"{L}: \"?\" em `{campo}`: {nome} ({chave})")
                elif not isinstance(v, str) and (campo, chave) != ("uso", "antibioticos"):
                    ver(campo, v, nome)
        elif isinstance(valor, list):
            for v in valor:
                if isinstance(v, str) and DUVIDA.search(v):
                    avisos.append(f"{L}: \"?\" em `{campo}`: {v[:70]}")
                else:
                    ver(campo, v, nome)
    for campo in ("dispositivos", "uso", "fontes"):
        ver(campo, leito[campo])
    return avisos


# ── peso e bombas ────────────────────────────────────────────────────────────
def _numero(v):
    """Número de um campo do JSON (aceita "66,5"); outra coisa -> None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip().replace(",", "."))
        except ValueError:
            return None
    return None


def _na_faixa(v, chave):
    lo, hi = FAIXA[chave]
    return v is not None and lo <= v <= hi


def _peso(leito, L):
    """`peso_kg` e `altura_cm`: dois números do leito, os dois opcionais."""
    erros, avisos = [], []
    kg = leito.get("peso_kg")
    if isinstance(kg, str) and kg.strip() == "?":
        avisos.append(f"{L}: `peso_kg` ilegível (\"?\"): nada por kg foi calculado")
    elif kg is not None and not _na_faixa(_numero(kg), "kg"):
        erros.append(f"{L}: `peso_kg` tem de ser número de 30 a 250 (veio {kg!r})")
    alt = leito.get("altura_cm")
    if alt is not None and not _na_faixa(_numero(alt), "altura_cm"):
        erros.append(f"{L}: `altura_cm` tem de ser número de 120 a 230 (veio {alt!r})")
    return erros, avisos


# item da prescrição que não é a bomba rodando: "a critério médico", "se necessário", "SOS", "sem uso"
SE_PRECISAR = re.compile(r"\bACM\b|\bSOS\b|sem uso|se necess|a crit[ée]rio", re.I)
# item que é a bomba rodando, e não a dose avulsa da mesma droga ("Fentanil 2 ml EV em bolus")
EM_BOMBA = re.compile(r"\bBIC\b|\bbomba\b|cont[íi]nu|ml/h|(?:mcg|µg|ug|mg|UI)(?:/kg)?/(?:min|h)\b", re.I)

# o que pode vir antes da droga no item que é a bomba dela: número, diluente, sal, via ("SF 0,9% 234 ml + …")
ANTES_DA_DROGA = re.compile(r"\d+(?:ml|amp|mg)?|s[fg]\d*|soro|fisiologico|glicosado|ad|agua|destilada|"
                            r"ml|mg|amp|ampolas?|ev|iv|bic|bomba|infusao|continua|solucao|de|do|da|em|com|"
                            r"(?:hemi|bi)?tartarato|cloridrato|citrato|sulfato")
# daqui em diante o item é condição ou conduta, e não a bomba que corre
CONDICAO = re.compile(r"[<>≤≥]|\b(?:se|caso|quando|enquanto|desmam\w*|reduzir|aumentar|titular|iniciar|associar|"
                      r"suspender)\b")


def _bomba_do_item(item):
    """Id da droga da tabela cuja bomba o item prescreve; None quando ele só a cita (condição, conduta, outra droga)."""
    texto, droga, fim = _sem_acento(item), None, None
    if SE_PRECISAR.search(item):
        return None
    for palavra in re.finditer(r"[a-z0-9]+", texto):
        citada = bic.mencionadas(palavra.group())
        if citada and droga and citada[0] != droga:
            fim = palavra.start()  # outra droga: o que vem depois é dela
            break
        if citada:
            droga = citada[0]
        elif not droga and not ANTES_DA_DROGA.fullmatch(palavra.group()):
            return None
    return droga if droga and EM_BOMBA.search(CONDICAO.split(texto[:fim])[0]) else None


def _infusoes(leito, ficha, L):
    """`infusoes_continuas`: droga da tabela, diluição da prescrição e vazão; e nada repetido à mão ao lado."""
    erros, avisos, ids = [], [], []
    for it in leito.get("infusoes_continuas") or []:
        nome = it["droga"]
        onde = f"{L}: `infusoes_continuas` ({nome})"
        d = bic.achar(nome)
        if d is None:
            erros.append(f"{onde}: droga fora da tabela das calculadoras ({', '.join(sorted(bic.TABELA))}): "
                         "deixe-a na linha manual da ficha e no texto")
            continue
        if d["id"] in ids:
            avisos.append(f"{onde}: {d['nome']} duas vezes em `infusoes_continuas` (troca de diluição?): conferir")
        ids.append(d["id"])
        amp = _numero(it.get("ampolas"))
        if not _na_faixa(amp, "ampolas"):
            erros.append(f"{onde}: `ampolas` tem de ser número de 0,1 a 50 (veio {it.get('ampolas')!r})")
            amp = None
        dil, vf = it.get("diluente_ml"), it.get("volume_final_ml")
        if dil is None and vf is None:
            erros.append(f"{onde}: falta `diluente_ml ou volume_final_ml` (da prescrição): sem isso não há "
                         "concentração")
        elif dil is not None and vf is not None:
            erros.append(f"{onde}: `diluente_ml` e `volume_final_ml` juntos: use um dos dois")
        else:
            chave, v = ("diluente_ml", dil) if dil is not None else ("volume_final_ml", vf)
            n = _numero(v)
            ml_amp = _numero(it.get("ml_por_ampola")) or d["ml"]
            if not _na_faixa(n, "ml"):
                erros.append(f"{onde}: `{chave}` tem de ser número de 0 a 1.000 ml (veio {v!r})")
            elif chave == "volume_final_ml" and n > 0 and amp and n < amp * ml_amp:
                erros.append(f"{onde}: `volume_final_ml` ({bic.fmt(n)} ml) menor que o das ampolas "
                             f"({bic.fmt(amp * ml_amp)} ml)")
        for k in ("mg_por_ampola", "ml_por_ampola"):
            if it.get(k) is not None and not (_numero(it[k]) or 0) > 0:
                erros.append(f"{onde}: `{k}` tem de ser número > 0 (veio {it[k]!r})")
        mlh = it.get("ml_h")
        if isinstance(mlh, (dict, list)):
            celulas = (motor.por_hora(mlh) or (None, []))[1] if isinstance(mlh, dict) else mlh
            fora = [v for v in celulas if _numero(v) is not None and not _na_faixa(_numero(v), "ml_h")]
            if fora:
                erros.append(f"{onde}: `ml_h` com vazão fora de 0 a 999 ml/h: {', '.join(map(str, fora))}")
        elif mlh is not None and not _na_faixa(_numero(mlh), "ml_h"):
            erros.append(f"{onde}: `ml_h` tem de ser número de 0 a 999 ml/h ou série por hora (veio {mlh!r})")

    # o motor escreve a droga (com dose) na linha DVA/SEDAÇÃO/BNM da ficha e no bloco: nada repetido à mão
    for rot, its in ficha.get("infusoes") or []:
        grupo = rot.strip().upper()
        if grupo not in bic.GRUPOS:
            continue
        for item in its:
            for i in bic.mencionadas(item):
                nome = bic.TABELA[i][0]
                if SE_PRECISAR.search(item):
                    continue
                if i in ids:
                    erros.append(f"{L}: `ficha.infusoes` linha {grupo} repete {nome} de `infusoes_continuas` (o motor "
                                 f"já escreve a droga, com a dose, nessa linha): tire o item manual \"{item[:50]}\"")
                else:
                    avisos.append(f"{L}: {nome} escrita à mão na linha {grupo} da ficha: em `infusoes_continuas` o "
                                  "motor calcula concentração e dose")
    for rot, its in ficha["sistemas"]:  # a prescrição inteira mora aqui: só a bomba repetida é erro
        if re.match(r"\s*(?:ACM|SUSPENS)", rot, re.I):
            continue
        for item in its:
            i = _bomba_do_item(item)
            if i in ids:
                erros.append(f"{L}: `ficha.sistemas` linha {rot} repete {bic.TABELA[i][0]} de `infusoes_continuas` (o "
                             f"motor já escreve a droga na ficha): tire o item manual \"{item[:50]}\"")
    for item in leito.get("ganhos") or []:
        for i in bic.mencionadas(item["nome"]):
            if i not in ids:
                avisos.append(f"{L}: {bic.TABELA[i][0]} em `ganhos` (\"{item['nome']}\") e fora de "
                              "`infusoes_continuas`: a evolução sai sem a dose")
    for linha in leito.get("outros_balanco") or []:
        for i in bic.mencionadas(linha):
            if i in ids and not SE_PRECISAR.search(linha):
                erros.append(f"{L}: `outros_balanco` repete {bic.TABELA[i][0]}, que já sai calculada de "
                             f"`infusoes_continuas`: tire a linha manual \"{linha[:50]}\"")
    return erros, avisos


def validar_leito(leito):
    """(erros, avisos) do conteúdo de um leito com a estrutura já conferida."""
    erros, avisos = [], []
    L = f"L{leito['leito']}"
    ficha = leito["ficha"]
    if not leito.get("dia_uti"):
        erros.append(f"{L}: falta `dia_uti`: a data de `admissao_uti` (\"{leito['admissao_uti']}\") não deu a conta")
    if ficha.get("dx") is not None:
        erros.append(f"{L}: `ficha.dx` foi renomeado para `ficha.hd` (hipóteses diagnósticas)")
    erros += _dispositivos(leito, L) + _textos_fixos(leito, L) + _siglas(leito, L) + _horas_da_folha(leito, L)
    for checa in (_coerencia(leito, ficha, L), _uso(leito, L), _gasometria(leito, L), _peso(leito, L),
                  _infusoes(leito, ficha, L)):
        erros += checa[0]; avisos += checa[1]

    for lado in ("ganhos", "perdas"):
        for item in leito.get(lado, []):
            if motor.classify(item.get("nome", "")) is None:
                erros.append(f"{L}: item de balanço \"{item.get('nome')}\" fora do dicionário do motor (CANON): "
                             "ficaria fora da conta e o BH sairia errado. Use um nome conhecido "
                             "(ex.: \"soro EV\", \"diurese SVD\") ou acrescente o termo ao CANON.")

    for campo, valor in leito.items():
        if campo in FORA_DO_BLOCO:
            continue
        for txt in _textos(valor):
            if "(revisar)" in txt.lower():
                erros.append(f"{L}: \"(revisar)\" em `{campo}`: dúvida vai para o Conferir, nunca para o bloco")
    for campo in ("alergia", "hd", "dia_uti", "problemas", "historia", "antecedentes", "muc", "exames_complementares",
                  "laboratorio", "terapias", "exame_fisico", "evolucao", "impressao", "conduta", "ficha", "sup_o2",
                  "dieta", "outros_balanco", "evacuacao"):
        for txt in _textos(leito.get(campo, [])):
            if DUVIDA.search(txt):
                avisos.append(f"{L}: \"?\" em `{campo}`: {txt[:70]}")
    avisos += _datas_ilegiveis(leito, L)
    for linha in leito["exames_complementares"]:
        if linha.strip().startswith("- ") and not EXAME_COM_DATA.search(linha):
            avisos.append(f"{L}: exame complementar sem a data entre parênteses: {linha[:60]}")
    for campo in ("dieta", "sup_o2", "outros_balanco"):  # texto livre não vira célula da grade
        com_barra = [txt for txt in _textos(leito.get(campo)) if " | " in txt]
        if com_barra:
            avisos.append(f"{L}: `{campo}` com \" | \": o texto sai só na evolução, não na grade da ficha "
                          f"(para sair na ficha, `ficha.infusoes`): {com_barra[0][:70]}")

    avisos += _suporte(leito, L)

    dieta = [it for rot, its in (ficha.get("infusoes") or []) if rot.strip().upper() == "DIETA" for it in its]
    if any(TNE.search(it) for it in dieta) and not any(AGUA.search(it) for it in dieta):
        avisos.append(f"{L}: DIETA em TNE sem a água pela sonda na ficha (pôr volume e frequência da prescrição; "
                      "sem água prescrita, escrever \"sem água prescrita\")")
    for rot, itens in (ficha.get("infusoes") or []) + (ficha.get("sistemas") or []):
        for it in itens:
            if ACM_NO_ITEM.search(it) and rot.strip().upper() != "ACM":
                avisos.append(f"{L}: \"{it[:50]}\" é ACM (a princípio suspenso): vai no bloco ACM, não em {rot}")
            if rot.strip().upper() == "PROFILAXIA" and not PROFILAXIA_TEV_LAMG.search(it):
                avisos.append(f"{L}: PROFILAXIA só tem TEV e LAMG; \"{it[:50]}\" vai em outro sistema")

    vazias = [f"`{c}`" for c in ("laboratorio", "exame_fisico", "impressao", "conduta")
              if not any(t.strip() for t in _textos(leito.get(c)))]
    if vazias:
        lista = " e ".join(x for x in (", ".join(vazias[:-1]), vazias[-1]) if x)
        avisos.append(f"{L}: sem {lista}: a evolução sai sem " + ("essa parte" if len(vazias) == 1 else "essas partes"))

    for linha in leito.get("impressao") or []:
        if SETAS.search(linha):
            avisos.append(f"{L}: seta ou \"=\" na Impressão (escrever a tendência em palavras): {linha[:70]}")
    conduta = [c for c in leito.get("conduta") or [] if c.strip()]
    numerados = [c.strip() for c in conduta if re.match(r"^\d+\.", c.strip())]
    if conduta and not any("profilax" in c.lower() for c in conduta):
        avisos.append(f"{L}: plano sem a linha de Profilaxias (TEV, LAMG, cabeceira)")
    elif numerados and "profilax" not in numerados[-1].lower():
        avisos.append(f"{L}: o último item do plano tem de ser Profilaxias (TEV, LAMG, cabeceira); está "
                      f"\"{numerados[-1][:60]}\"")
    n_imp = len([x for x in (leito.get("impressao") or []) if x.strip() and not x.strip().startswith("=>")])
    if conduta and len(numerados) < n_imp:
        avisos.append(f"{L}: {n_imp} problema(s) na Impressão e só {len(numerados)} item(ns) no plano")
    n_vig = len(ficha.get("vigiar") or [])
    if not 3 <= n_vig <= 7:
        avisos.append(f"{L}: {n_vig} pendência(s) na ficha (o combinado é de 3 a 7)")
    if len(leito.get("alertas") or []) > 3:
        avisos.append(f"{L}: {len(leito['alertas'])} alertas (até 3, frases curtas)")
    return erros, avisos


def _norm(txt):
    return re.sub(r"[\s·,;|]+", " ", str(txt).replace("**", "")).strip().lower()


NUMERO = re.compile(r"\d+(?:[.,]\d+)*")
NOME_DROGA = re.compile(r"^\s*\**([A-Za-zÀ-ú][A-Za-zÀ-ú-]+)")


def _atbs(texto):
    """Nomes de droga (comercial e genérico entre parênteses) de um texto de ATB."""
    nomes = set()
    for generico in re.findall(r"\(([A-Za-zÀ-ú][A-Za-zÀ-ú +-]+)\)", texto):
        nomes.update(g.strip().lower() for g in generico.split("+") if g.strip())
    sem_parenteses = re.sub(r"\([^)]*\)", " ", texto)
    for parte in re.split(r"[;·]|\s\+\s", sem_parenteses):
        m = NOME_DROGA.match(parte.replace("ATB:", ""))
        if m:
            nomes.add(m.group(1).lower())
    return nomes


def _valores_num(n):
    """"141.000" -> (141000.0, 141.0); "10,10" -> (10.1,); "7,319" também 7,32 (a ficha arredonda o pH: labs_72h).
    Para comparar pelo número, não pelo texto."""
    t = n.replace(".", "").replace(",", ".") if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", n) else n.replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        return ()
    return (round(v, 3), round(v / 1000, 3)) if v >= 1000 else (round(v, 3), round(v, 2), round(v * 1000, 3))


def _atuais(linha):
    """Valor atual de cada série da linha da ficha ("Hb 9,8 => 10,4 => 10,6 | Plaq 143 => 133 mil" -> 10,6 e 133):
    o primeiro número depois do último "=>" de cada trecho; trecho sem série, todos os números."""
    out = []
    for trecho in re.split(r"[|·]", linha.replace("**", "")):
        trecho = re.sub(r"\(\s*\d{1,2}\s*h\s*\)|\(\d{1,2}/\d{1,2}[^)]*\)", " ", trecho)  # "(13 h)", "(26/11)"
        if "=>" in trecho:
            n = NUMERO.findall(trecho.rsplit("=>", 1)[1])
            out += n[:1]
        else:
            out += NUMERO.findall(trecho)
    return out


def _coerencia(leito, ficha, L):
    """Cópias do mesmo dado no leito e no bloco `ficha` têm de bater."""
    erros, avisos = [], []
    if not leito.get("hd") and not ficha.get("hd"):
        erros.append(f"{L}: falta `hd` (ou `ficha.hd`)")
    for campo, chave, no_leito in (("alergia", "alergia", leito["alergia"]), ("hd", "hd", leito.get("hd")),
                                   ("dispositivos", "disp", motor.fixos.disp_da_ficha(leito))):
        na_ficha = ficha.get(chave)
        if no_leito and na_ficha and _norm(no_leito) != _norm(na_ficha):
            msg = f"{campo} diverge: leito \"{no_leito}\" × ficha \"{na_ficha}\" (a ficha imprime o da ficha)"
            (erros if chave == "alergia" else avisos).append(f"{L}: {msg}")
    lab_txt = " ".join(leito.get("laboratorio") or [])
    numeros_lab = {v for n in NUMERO.findall(lab_txt) for v in _valores_num(n)}
    # 28/11/2026: a ficha tem a série de 72 h e a evolução só anterior => atual. Confere só o valor atual de cada
    # série (o último), pelo número: 10,10 = 10,1 e 141.000 = 141 mil.
    faltam = [n for linha in (ficha.get("lab") or []) for n in _atuais(linha)
              if not (set(_valores_num(n)) & numeros_lab)]
    if lab_txt and faltam:
        avisos.append(f"{L}: lab da ficha com número que não está em `laboratorio`: {', '.join(dict.fromkeys(faltam))}")
    # a linha ATB da ficha e o Uso são o mesmo dado: comercial ou genérico, um nome em comum basta
    na_ficha = [it for rot, its in ficha["infusoes"] + ficha["sistemas"] if rot.strip().upper() == "ATB" for it in its
                if not SE_PRECISAR.search(it) and "suspens" not in it.lower()]
    em_uso = [a["nome"] for a in leito["uso"]["antibioticos"]]
    nomes_da_ficha, nomes_em_uso = (set().union(*map(_atbs, x)) for x in (na_ficha, em_uso))
    for nome in em_uso:
        if not _atbs(nome) & nomes_da_ficha:
            avisos.append(f"{L}: {nome} está em `uso.antibioticos` e fora da linha ATB da ficha")
    for item in na_ficha:
        if not _atbs(item) & nomes_em_uso:
            avisos.append(f"{L}: ATB da ficha fora de `uso.antibioticos`: {item[:60]}")
    return erros, avisos


def validar(plantao):
    """Devolve (erros, avisos) do plantão inteiro, cru ou preparado. Fora do contrato, só os erros da estrutura: o
    conteúdo supõe os campos e os tipos certos. Os avisos da contagem dos dias não vêm aqui: são do motor."""
    erros, avisos = contrato.validar_estrutura(plantao), []
    if erros:
        return erros, avisos
    data = plantao["meta"]["data"]
    if not motor.ler_data(data):  # sem ela, o título sai errado e os dias de UTI e do antibiótico ficam sem conta
        return [f"meta: `data` ({data}) não existe no calendário"], avisos
    plantao, _ = motor.preparar(plantao)
    vistos = set()
    for leito in plantao["leitos"]:
        n = leito["leito"]
        if n in vistos:
            erros.append(f"L{n}: leito repetido no JSON")
        vistos.add(n)
        e, a = validar_leito(leito)
        erros += e; avisos += a
    return erros, avisos


def main():
    plantao = contrato.ler_arquivo(sys.argv[1])
    erros, avisos = validar(plantao)
    if not erros:
        avisos = motor.preparar(plantao)[1] + avisos  # os da contagem dos dias
    for e in erros:
        print("ERRO: " + e)
    for a in avisos:
        print("aviso: " + a)
    print("Validação: " + ("OK" if not erros else f"{len(erros)} erro(s)"))
    sys.exit(2 if erros else 0)


if __name__ == "__main__":
    main()
