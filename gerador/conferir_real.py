#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
conferir_real.py — confere o leitor, os blocos fixos e a gramática contra as evoluções e admissões reais. A pasta é a de
um plantão (inputs, outputs e a subpasta do turno seguinte) ou a que tem vários; ele lê cada .docx e .txt da árvore, menos
o arquivo de trava do editor ("~$...", ".~lock..."), e confere cada evolução e admissão, leito a leito:

  1. blocos fixos: lê (evolucao_anterior), passa para o contrato, confere a estrutura (contrato.py), escreve de volta
     (motor.fixos) e compara com o texto de origem, linha a linha. A linha que só muda no ponto final, no espaço, na
     ordem do título, na grafia do dia de UTI ("03°") ou no D que o motor acrescenta ao antibiótico volta igual, mas é
     listada à parte, com o motivo. O recuo da linha não conta. O D que a origem traz tem de ser o do motor;
  2. conservação: toda linha com texto está num campo lido, num aviso do leitor, no que o motor escreveu de volta (igual,
     ou com cada palavra, data e número dela na linha do mesmo campo) ou numa seção que se refaz a cada plantão (sinais
     vitais, eventos, chegada na admissão, CLCR). Leito em que o leitor não reconhece bloco nenhum: todas as linhas ficam
     sem destino;
  3. blocos do dia: cada linha contra a gramática (gramatica.py). Sinais vitais + balanço e laboratório são texto do
     motor, e linha recusada ali é erro. Exame físico, eventos, impressão e plano são texto dele: a linha em outra forma
     é listada com o motivo;
  4. par de dias: a evolução e a do dia seguinte do mesmo leito e do mesmo nome, em qualquer pasta, com o que mudou nos
     blocos fixos, fora o dia de UTI e o D do antibiótico. É edição dele: lista, sem falhar.

A tela traz só arquivo, leito, bloco e número da linha (a do arquivo, com as vazias); `--texto` mostra as linhas. No fim,
o resumo em números: por arquivo e no total ou, na pasta com vários plantões, por plantão e no total.
Código de saída: 0 = nenhuma linha se perde e, nos documentos de 20/12/2026 em diante, os blocos fixos voltam iguais e
dentro do contrato, e a gramática aceita as linhas do motor; 1 = o contrário, documento dessa data em diante sem bloco
fixo ou sem leitura, ou nada para conferir. No documento anterior a essa data só a linha perdida reprova: a forma antiga
e o documento sem leito reconhecido são listados. Sem data legível no título, vale a do nome do arquivo ou da pasta mais
próxima ("20-12-26-...") e, no documento sem leitura, a do começo do texto; sem nenhuma, o documento é novo.

Uso: python3 gerador/conferir_real.py <pasta> [--texto]
"""
import argparse
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

import contrato
import evolucao_anterior
import gramatica
import motor
from motor import fixos

FORMATO_DESDE = date(2026, 12, 20)
FIXOS = ("cabeçalho", "abertura", "antecedentes", "dispositivos", "uso", "exames complementares")
DE_TRAVA = ("~$", "\uff5e$", ".")  # o Word grava "~$", às vezes com o til largo; o LibreOffice, ".~lock."
REFEITOS_NO_DIA = ("sinais vitais e balanço", "eventos", "chegada")  # o leitor larga de propósito
CAMPOS_FIXOS = [c for c in evolucao_anterior.NO_CONTRATO if c not in ("exame_fisico", "plano_anterior")] + ["fontes"]
SO_FORMA = {"a", "e", "o", "i", "d", "di", "º", "ª", "kg", "kgs", "cm", "m"}
DIA_DE_UTI = re.compile(r"\bem\s+0*(\d+)\s*[º°ªo]\s*dia\b")
ATB_EM_USO = re.compile(r"\((?:D\s?(?P<d>\d+|\?),?\s*)?(?:D?I:\s*)?(?P<inicio>\d\d/\d\d/\d\d|\?)\s*-\s*Atual\)")


PARTES_DO_TITULO = (r"^EVOLUÇÃO\b", r"\bDIURN[AO]\b|\bNOTURN[AO]\b", r"\bUTI \d+\b", r"\b\d\d/\d\d/\d\d\b")


def _titulo_em_ordem(linha):
    """O título com turno, UTI e data na ordem do motor. Volta como está quando falta um deles, quando sobra mais que os
    separadores ou quando há espaço repetido, que é outro motivo."""
    partes, resto = [], linha
    for rx in PARTES_DO_TITULO:
        m = re.search(rx, linha)
        if not m:
            return linha
        partes.append(m.group())
        resto = resto.replace(m.group(), "", 1)
    return linha if re.search(r"[^\s|/,–—-]", resto) or "  " in linha else " ".join(partes)


# o que o motor escreve do jeito dele sem mudar o que a linha diz: motivo e a forma comum aos dois lados
TOLERADO = {
    "espaço": lambda x: re.sub(r"\s+(?=\.$)", "", " ".join(x.split())),
    "ponto final": lambda x: re.sub(r"\.$", "", x),
    "ordem do título": _titulo_em_ordem,
    "dia de UTI": lambda x: DIA_DE_UTI.sub(r"em \1º dia", x),
    "D do antibiótico": lambda x: ATB_EM_USO.sub(r"(\g<inicio> - Atual)", x),
}


@dataclass
class Bloco:
    nome: str
    iguais: int = 0  # com as refeitas
    refeitas: list = field(default_factory=list)  # [(número, texto, motivos)]: iguais, escritas de outro jeito
    diferentes: list = field(default_factory=list)  # [(número da linha, texto)] da origem
    sobras: list = field(default_factory=list)  # linhas que o motor escreve e a origem não tem

    @property
    def total(self):
        return self.iguais + len(self.diferentes)

    @property
    def igual(self):
        return not self.diferentes and not self.sobras


@dataclass
class Leito:
    arquivo: str
    leito: str
    documento: str
    data: date | None
    origem: dict  # {bloco fixo: [(número, texto)]}
    blocos: list
    perdidas: list  # [(número, texto)]
    do_dia: dict  # {seção do dia: quantas linhas, com o título}
    recusadas: list  # [(seção, motivo, número, texto)] das seções que o motor escreve
    listadas: list  # [(seção, motivos, número, texto)] das de texto livre
    contrato: list  # erros da estrutura nos blocos fixos
    lido: dict  # o que o leitor devolveu
    trecho: tuple  # as linhas do leito no arquivo: linhas[início:fim]

    @property
    def exigido(self):
        return _exigido(self.data)

    @property
    def tem_fixos(self):
        return _tem_fixos(self.origem)

    @property
    def fixos_iguais(self):
        return self.tem_fixos and all(b.igual for b in self.blocos)

    @property
    def certo(self):
        return not self.perdidas and (not self.exigido
                                      or self.fixos_iguais and not self.contrato and not self.recusadas)


@dataclass
class Documento:
    arquivo: str
    data: date | None
    abre: bool = True
    leitos: list = field(default_factory=list)  # [] quando nenhum trecho é de evolução nem de admissão

    @property
    def exigido(self):
        return _exigido(self.data)

    @property
    def clinico(self):
        """O nome diz evolução ou admissão, ou o leitor achou uma."""
        return bool(self.leitos or re.search(r"evolu|admiss", Path(self.arquivo).name, re.I))

    @property
    def certo(self):
        return all(r.certo for r in self.leitos) and bool(self.leitos or not self.clinico or not self.exigido)


@dataclass
class Par:
    leito: str
    anterior: Leito
    seguinte: Leito
    blocos: list  # [(bloco, iguais, linhas que saíram, linhas que entraram)]


# ── a data ───────────────────────────────────────────────────────────────────
def _exigido(data):
    """O documento está no formato novo? O que não tem data em lugar nenhum conta como novo."""
    return data is None or data >= FORMATO_DESDE


def _data_do_nome(arquivo):
    """"20/12/26" de "20-12-26-uti2-evolucoes.docx" ou, sem ela, da pasta mais próxima com o nome assim; ou "?"."""
    caminho = Path(arquivo).resolve()
    for nome in (caminho.name, *(p.name for p in caminho.parents)):
        m = re.match(r"(\d\d)-(\d\d)-(\d\d)(?!\d)", nome)
        data = m and motor.ler_data("/".join(m.groups()))
        if data:
            return f"{data:%d/%m/%y}"
    return "?"


def _data_do_comeco(linhas):
    """A data completa mais acima nas cinco primeiras linhas com texto, ou None."""
    return next(filter(None, map(evolucao_anterior._data, [x for x in linhas if x.strip()][:5])), None)


# ── o texto de origem, por seção ─────────────────────────────────────────────
DO_LEITOR = {"laboratorio_anterior": "laboratório", "impressao_anterior": "impressão", "plano_anterior": "plano"}
NA_LINHA_DO_ROTULO = re.compile(r"(dispositivos|exames complementares)\s*:\s*(?=\S)")


def _aberta(linha, atual):
    """A seção que o título abre: a da gramática ou, nos títulos que só o leitor conhece ("Conduta:"), a mesma dele."""
    if gramatica.secao(linha):
        return gramatica.secao(linha)
    if atual in ("dispositivos", "uso", "exames complementares") and \
            evolucao_anterior.SINAIS_VITAIS.match(evolucao_anterior._norm(linha)):
        return "sinais vitais e balanço"  # o título e os valores numa linha só
    titulo = DO_LEITOR.get(evolucao_anterior._titulo(linha))
    return None if (atual, titulo) == ("exames complementares", "laboratório") else titulo


def _secoes(linhas, inicio, fim, admissao):
    """({seção: [(número, texto)]}, títulos) do leito: as linhas com texto, na seção em que estão no arquivo."""
    secoes, titulos, atual = {"cabeçalho": [(inicio + 1, linhas[inicio])]}, {}, "cabeçalho"
    na_linha = False  # a seção corrente abriu numa linha só ("DISPOSITIVOS: <um>; <outro>")
    for i in range(inicio + 1, fim):
        linha = linhas[i].strip()
        if not any(c.isalnum() for c in linha):
            continue
        aberta = _aberta(linha, atual)
        if aberta:
            atual = "chegada" if admissao and aberta == "sinais vitais e balanço" else aberta
            titulos[atual], na_linha = (i + 1, linha), False
            continue
        base = evolucao_anterior._norm(linha)
        rotulo = atual in (*FIXOS, *REFEITOS_NO_DIA, "texto conservado") and NA_LINHA_DO_ROTULO.match(base)
        if rotulo:
            atual, linha, na_linha = rotulo[1], linha[rotulo.end():], True
        elif na_linha and (evolucao_anterior.LINHA_DO_PESO.match(base)
                           or any(rx.match(base) for rx in evolucao_anterior.ROTULOS.values())):
            atual, na_linha = "antecedentes", False
        elif atual not in FIXOS and evolucao_anterior.titulo_antigo(linha):
            atual = "texto conservado"
        if atual == "cabeçalho" and linha.startswith("Paciente"):
            atual = "abertura"
        elif atual == "abertura" and not re.match(r"\d+\s*[.)–-]|=>", linha):
            atual = "antecedentes"
        elif atual == "cabeçalho" and len(secoes["cabeçalho"]) == 2:
            atual = "antecedentes"
        retrato = admissao and atual == "antecedentes" and re.match(r"Admissão\s*\(", linha)
        secoes.setdefault("chegada" if retrato else atual, []).append((i + 1, linha))
    return secoes, titulos


# ── os blocos fixos, ida e volta ─────────────────────────────────────────────
def _tem_fixos(secoes):
    """Há bloco fixo reconhecido? Só cabeçalho e texto solto depois dele não contam."""
    return any(secoes.get(b) for b in FIXOS if b not in ("cabeçalho", "antecedentes"))


def _refeita(linha, fora=None):
    """A linha sem o que o motor escreve do jeito dele (TOLERADO), menos o motivo `fora`."""
    for motivo, comum in TOLERADO.items():
        if motivo != fora:
            linha = comum(linha)
    return linha


def _motivos(dele, do_motor):
    """Em que as duas linhas diferem: tirado só aquele motivo da tolerância, elas deixam de ser iguais."""
    return [m for m in TOLERADO if _refeita(dele.strip(), m) != _refeita(do_motor.strip(), m)]


def _outro_d(dele, do_motor):
    """O D do antibiótico que a origem traz é diferente do que o motor contou?"""
    pares = zip(ATB_EM_USO.finditer(dele), ATB_EM_USO.finditer(do_motor))
    return any((a["d"] or "?") != "?" and (b["d"] == "?" or int(a["d"]) != int(b["d"])) for a, b in pares)


def _comparar(nome, origem, do_motor):
    bloco = Bloco(nome)
    a, b = [_refeita(x) for _, x in origem], [_refeita(x) for x in do_motor]
    for tipo, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tipo != "equal":
            bloco.diferentes += origem[i1:i2]
            bloco.sobras += do_motor[j1:j2]
            continue
        for (n, dele), nova in zip(origem[i1:i2], do_motor[j1:j2]):
            if _outro_d(dele, nova):
                bloco.diferentes.append((n, dele))
                bloco.sobras.append(nova)
                continue
            bloco.iguais += 1
            motivos = _motivos(dele, nova)
            if motivos:
                bloco.refeitas.append((n, dele, motivos))
    return bloco


def _plantao(lido, numero, secoes, dia):
    """O leito lido como plantão de um leito, na data do próprio documento (`dia`). O que os blocos fixos não trazem
    (ficha, data da prescrição) vai vazio, só para a estrutura fechar."""
    titulo = " ".join(x for _, x in secoes["cabeçalho"][1:])
    unidade = re.search(r"\bUTI \d+\b", titulo)
    idade = re.match(r"Paciente (?:de )?(\d+)", secoes.get("abertura", [(0, "")])[0][1])
    leito = {"leito": numero, "idade_sexo": f"{idade.group(1) if idade else '?'} anos", "alergia": "?",
             "ficha": {"infusoes": [], "sistemas": [], "vigiar": [], "lab": []},
             **evolucao_anterior.para_o_contrato(lido)}
    if "admissao_uti" not in leito:
        leito["dia_uti"] = "?"
    meta = {"contrato": 2, "unidade": unidade.group() if unidade else "?", "data_prescricao": "?",
            "data": f"{dia or FORMATO_DESDE:%d/%m/%Y}", "turno": "noturno" if "NOTURN" in titulo else "diurno"}
    return motor.preparar({"meta": meta, "leitos": [leito]})[0]


def _fixos_do_motor(plantao, admissao):
    leito, meta = plantao["leitos"][0], plantao["meta"]
    paciente, titulo = fixos.cabecalho(leito, meta)
    return {"cabeçalho": [paciente] if admissao else [paciente, titulo], "abertura": fixos.abertura(leito),
            "antecedentes": fixos.antecedentes(leito),
            "dispositivos": fixos.dispositivos(leito), "uso": fixos.uso(leito, meta["data"]),
            "exames complementares": fixos.exames_complementares(leito)}


def _contrato(plantao):
    """Os erros da estrutura que são dos blocos fixos."""
    return [e for e in contrato.validar_estrutura(plantao) if any(re.search(rf"`{c}\b", e) for c in CAMPOS_FIXOS)]


# ── conservação ──────────────────────────────────────────────────────────────
def _textos(valor):
    if isinstance(valor, dict):
        valor = list(valor.values())
    if isinstance(valor, list):
        return [t for v in valor for t in _textos(v)]
    return [valor] if isinstance(valor, str) else []


def _do_cabecalho(linha, lido):
    """A linha é a do paciente, com o nome lido, ou o título do documento, com a data lida ou sem data nenhuma."""
    dia = motor.ler_data(lido["data"])
    return bool(lido["nome"] and lido["nome"] in linha or evolucao_anterior.TITULO_DO_DOCUMENTO.search(linha)
                and (not re.search(r"\d/\d", linha) or dia and re.search(f"{dia:%d/%m}/(?:20)?{dia:%y}", linha)))


def _palavras(txt):
    """As palavras, as datas e os números da linha, sem o que é só forma (acento, caixa, unidade do peso, "I:")."""
    txt = re.sub(r"(\d\d/\d\d/)20(\d\d)\b", r"\1\2", evolucao_anterior._norm(txt))
    palavras = re.findall(r"\d+(?:[/.,]\d+)*|[^\W\d_]+", txt)
    return {x.lstrip("0") or x if x.isdigit() else x for x in palavras} - SO_FORMA


def _contida(linha, *escritas):
    """Cada palavra, data e número da linha está nas escritas? A data sem ano vale pela que tem o ano."""
    dele, delas = _palavras(linha), _palavras(" ".join(escritas))
    return bool(dele) and all(x in delas or "/" in x and any(y.startswith(x + "/") for y in delas) for x in dele)


def _peso_no_campo(linha, lido, avisos):
    """A linha do peso, com a altura em metro ou em centímetro: o que ela diz está nos campos ou num aviso do peso. O
    que qualifica a medida ("aprox.", a fonte entre parênteses) e o que é conta (IMC, peso predito) não contam."""
    linha = evolucao_anterior.PESO_CALCULADO.sub("", evolucao_anterior._norm(linha))
    linha = re.sub(rf"composicao corporal|\b(?=peso|altura)(\w+){evolucao_anterior.QUALIFICADOR}|"
                   + evolucao_anterior.FONTE, r" \1 ", linha)
    em_cm = re.sub(r"\b([12])[.,](\d\d)\b(?!\s*kg)", r"\1\2", linha)
    medidas = {c: lido[c] for c in ("peso_kg", "altura_cm") if c in lido}
    return _contida(em_cm, *fixos.antecedentes(medidas), *(a for a in avisos if "linha do peso" in a))


def _uso_no_campo(item, uso, data):
    """O item do Uso está no campo dele: o que ele diz está na linha que o motor escreve só desse campo."""
    rotulo = evolucao_anterior.ROTULO_DO_USO.match(evolucao_anterior._norm(item))
    if not rotulo or rotulo.lastgroup not in uso:
        return False
    campos = {rotulo.lastgroup: uso[rotulo.lastgroup]}
    if campos == {"antibioticos": []} and uso.get("antibioticos_previos"):  # a linha só com os cursos encerrados
        campos["antibioticos_previos"] = uso["antibioticos_previos"]
    return _contida(item[rotulo.end():], *fixos.uso({"uso": campos}, data))


def _no_campo(secao, texto, lido, avisos, plantao, achada):
    """O que a linha diz, em outra forma, está inteiro no campo do bloco dela? `achada(x)`: o texto está na leitura."""
    peso = evolucao_anterior.LINHA_DO_PESO.search(evolucao_anterior._norm(texto))
    if peso:
        antes = texto[:peso.start()].strip()
        return (not antes or achada(antes)) and _peso_no_campo(texto[peso.start():], lido, avisos)
    leito = plantao["leitos"][0]
    if secao == "abertura":
        m = evolucao_anterior.ABERTURA.match(texto)
        return bool(m) and _contida(texto[:m.start("resto")], *fixos.abertura(leito)[:1]) \
            and (not m["resto"] or achada(m["resto"]))
    if secao == "dispositivos":
        itens = list(filter(None, re.split(r"\s*;\s*", texto)))
        return all(achada(x) or any(_contida(x, y) for y in fixos.dispositivos(leito)) for x in itens)
    if secao == "uso":
        cortes = [0, *(x for m in evolucao_anterior.SEPARA_ITENS.finditer(evolucao_anterior._norm(texto))
                       for x in m.span()), len(texto)]
        itens = [texto[a:b].strip() for a, b in zip(cortes[::2], cortes[1::2])]
        return all(achada(x) or _uso_no_campo(x, lido["uso"], plantao["meta"]["data"]) for x in itens if x)
    return False


def _perdidas(secoes, lido, avisos, blocos, plantao):
    """As linhas que não estão em campo lido, em aviso, no que voltou igual nem no que se refaz a cada plantão."""
    lidas = {fixos.sem_tipografia(x) for campo, v in lido.items() if campo != "linhas_da_fonte" for x in _textos(v)}
    voltaram = {n for b in blocos for n, _ in secoes.get(b.nome, [])} - {n for b in blocos for n, _ in b.diferentes}
    com_outro_d = {_refeita(x) for b in blocos for x in b.sobras}  # lida, com o D que o motor contou
    dos_avisos = " ".join(" ".join(a.split()) for a in avisos)
    perdidas = []

    def achada(texto):
        limpa = fixos.sem_tipografia(texto)
        return limpa in lidas or evolucao_anterior.NUMERO_DA_LISTA.sub("", limpa) in lidas or limpa in dos_avisos
    for secao, linhas in secoes.items():
        for n, texto in linhas:
            limpa = fixos.sem_tipografia(texto)
            if not (secao in REFEITOS_NO_DIA or n in voltaram or achada(texto) or _refeita(texto) in com_outro_d
                    or limpa.startswith("CLCR (Cockcroft-Gault):")
                    or secao == "cabeçalho" and _do_cabecalho(limpa, lido)
                    or _no_campo(secao, texto, lido, avisos, plantao, achada)):
                perdidas.append((n, texto))
    return sorted(perdidas)


# ── um arquivo ───────────────────────────────────────────────────────────────
def _do_dia(secoes, titulos):
    """({seção: quantas linhas}, as recusadas do motor, as listadas do texto livre) dos blocos do dia."""
    linhas = {s: [titulos[s], *secoes.get(s, [])] for s in gramatica.DO_MOTOR + gramatica.TEXTO_LIVRE if s in titulos}

    def fora(das, conferir_secao):
        return [(s, motivo, *linhas[s][i]) for s in das if s in linhas
                for i, motivo in conferir_secao(s, [x for _, x in linhas[s]])]
    return ({s: len(ls) for s, ls in linhas.items()}, fora(gramatica.DO_MOTOR, gramatica.recusadas),
            fora(gramatica.TEXTO_LIVRE, gramatica.listadas))


def _do_leito(linhas, inicio, fim, numero, arquivo, data_do_nome):
    """(Leito, o trecho é de evolução ou admissão?) do trecho que o cabeçalho na linha `inicio` abre."""
    lidos, avisos = evolucao_anterior.ler(linhas[inicio:fim], data_do_nome)
    lido = lidos[numero]
    admissao = lido["documento"] == "admissão"
    data = motor.ler_data(lido["data"])
    secoes, titulos = _secoes(linhas, inicio, fim, admissao)
    plantao = _plantao(lido, numero, secoes, data)
    do_motor = _fixos_do_motor(plantao, admissao)
    if "alergia" not in lido:
        do_motor["antecedentes"] = [x for x in do_motor["antecedentes"] if x != "Alergias: ?"]
    # no formato antigo, o documento só com os blocos do dia não tem o que comparar
    compara = _tem_fixos(secoes) or _exigido(data)
    origem = {b: secoes.get(b, []) for b in FIXOS} if compara else {}
    if compara and admissao:
        origem["cabeçalho"] = origem["cabeçalho"][:1]
    blocos = [_comparar(b, origem[b], do_motor[b]) for b in origem]
    if titulos or any(lido[c] for c in (*evolucao_anterior.LISTAS, "uso")):
        perdidas = _perdidas(secoes, lido, avisos, blocos, plantao)
    else:
        perdidas = sorted(x for ls in secoes.values() for x in ls if x[0] != inicio + 1)
    return (Leito(arquivo, numero, lido["documento"], data, origem, blocos, perdidas,
                  *_do_dia(secoes, titulos), _contrato(plantao) if compara else [], lido, (inicio, fim)),
            any(lido[c] for c in ("problemas", "dispositivos", "uso", "exame_fisico", "plano_anterior")))


def _do_arquivo(arquivo, nome):
    """O Documento, com todos os leitos que têm cabeçalho; sem leito quando nenhum deles é evolução nem admissão."""
    data = motor.ler_data(_data_do_nome(arquivo))
    try:
        linhas = evolucao_anterior.linhas_do_arquivo(arquivo)
    except Exception:  # vazio, cortado ou de outro formato: o python-docx tem um erro para cada caso
        return Documento(nome, data, abre=False)
    linhas = [unicodedata.normalize("NFC", x) for x in linhas]  # como o leitor
    inicios = evolucao_anterior.cabecalhos(linhas)[0]
    lidos = [_do_leito(linhas, i, fim, numero, nome, _data_do_nome(arquivo))
             for (i, numero, _), fim in zip(inicios, [x[0] for x in inicios[1:]] + [len(linhas)])]
    if any(clinico for _, clinico in lidos):
        return Documento(nome, data, leitos=[leito for leito, _ in lidos])
    return Documento(nome, data or _data_do_comeco(linhas))


# ── a evolução anterior e a seguinte ─────────────────────────────────────────
def _mudancas(anterior, seguinte):
    """[(bloco, iguais, linhas que saíram, linhas que entraram)], sem o título, o dia de UTI e o D do antibiótico."""
    blocos = []
    for nome in FIXOS[1:]:
        a, b = (d.origem[nome] for d in (anterior, seguinte))
        chaves = [[re.sub(r"\bem \d+º dia", "em Nº dia", _refeita(x)) for _, x in lado] for lado in (a, b)]
        saiu, entrou, iguais = [], [], 0
        for tipo, i1, i2, j1, j2 in SequenceMatcher(None, *chaves, autojunk=False).get_opcodes():
            if tipo == "equal":
                iguais += i2 - i1
            else:
                saiu += [n for n, _ in a[i1:i2]]
                entrou += [n for n, _ in b[j1:j2]]
        blocos.append((nome, iguais, saiu, entrou))
    return blocos


def pares(leitos):
    """[Par]: cada documento com o da véspera mais parecido com ele, no mesmo leito e com o mesmo nome."""
    def paciente(r):
        return r.leito, evolucao_anterior._norm(" ".join(r.lido["nome"].split()))
    com_fixos = {}  # {(leito, nome, data): [Leito]}
    for r in leitos:
        if r.tem_fixos and r.data and r.lido["nome"]:
            com_fixos.setdefault((*paciente(r), r.data), []).append(r)
    achados = []
    for (leito, nome, data), seguintes in com_fixos.items():
        vespera = com_fixos.get((leito, nome, data - timedelta(days=1)), [])
        for seguinte in seguintes if vespera else ():
            candidatos = [Par(leito, r, seguinte, _mudancas(r, seguinte)) for r in vespera]
            achados.append(min(candidatos, key=lambda p: sum(len(s) + len(e) for _, _, s, e in p.blocos)))
    return achados


# ── a pasta ──────────────────────────────────────────────────────────────────
def documentos(pasta):
    """[Documento] de cada .docx e .txt da árvore, menos os de trava."""
    pasta = Path(pasta)
    return [_do_arquivo(x, x.relative_to(pasta).as_posix()) for x in sorted(pasta.rglob("*"))
            if x.is_file() and x.suffix.lower() in (".docx", ".txt") and not x.name.startswith(DE_TRAVA)]


def conferir(pasta):
    """([Leito] de todos os arquivos da pasta, [Par] de evoluções seguidas)."""
    leitos = [r for d in documentos(pasta) for r in d.leitos]
    return leitos, pares(leitos)


def _por_plantao(docs):
    """{plantão: [Leito]} quando há leitos em mais de uma subpasta, ou None: com inputs ou outputs, a pasta é a de um
    plantão só."""
    plantoes = {}
    for d in docs:
        plantoes.setdefault(d.arquivo.split("/")[0] if "/" in d.arquivo else "(na raiz)", []).extend(d.leitos)
    com_leitos = [nome for nome, leitos in plantoes.items() if leitos and nome != "(na raiz)"]
    de_um_so = any(re.fullmatch(r"(?:in|out)puts?", nome, re.I) for nome in plantoes)
    return None if de_um_so or len(com_leitos) < 2 else plantoes


def _numeros(numeros):
    return ("linha " if len(numeros) == 1 else "linhas ") + ", ".join(map(str, numeros))


def _imprimir(r, com_texto):
    data = f"{r.data:%d/%m/%y}" if r.data else "sem data"
    print(f"  L{r.leito} {r.documento} {data}" + ("" if r.exigido else " (formato antigo: só lista)"))

    def textos(linhas):
        for n, texto in linhas if com_texto else ():
            print(f"        {n}: {texto}")
    for b in r.blocos:
        detalhe = f", {len(b.refeitas)} em outra forma: " if b.refeitas else ""
        detalhe += ", ".join(f"{n} ({' + '.join(motivos)})" for n, _, motivos in b.refeitas)
        if b.diferentes:
            detalhe += f"; diferente: {_numeros([n for n, _ in b.diferentes])}"
        if b.sobras:
            detalhe += f"; {len(b.sobras)} linha(s) só no texto do motor"
        print(f"    {b.nome}: {b.iguais - len(b.refeitas)} de {b.total} idênticas{detalhe}")
        textos([(n, texto) for n, texto, _ in b.refeitas])
        textos(b.diferentes + [("só no texto novo", x) for x in b.sobras])
    if r.exigido and not r.tem_fixos:
        print("    nenhum bloco fixo reconhecido")
    print("    linhas sem destino: " + (_numeros([n for n, _ in r.perdidas]) if r.perdidas else "nenhuma"))
    textos(r.perdidas)
    for erro in r.contrato:  # a mensagem do contrato cita o valor
        print(f"    fora do contrato: {erro if com_texto else ', '.join(re.findall(r'`([^`]+)`', erro)[:1])}")
    for fora, rotulo in ((r.recusadas, "a gramática recusa em {}"), (r.listadas, "{}, em outra forma")):
        for secao in dict.fromkeys(s for s, _, _, _ in fora):
            linhas = [(m if isinstance(m, str) else " + ".join(m), n, texto) for s, m, n, texto in fora if s == secao]
            print(f"    {rotulo.format(secao)}: " + ", ".join(f"{n} ({motivo})" for motivo, n, _ in linhas))
            textos([(n, texto) for _, n, texto in linhas])


def _por_motivo(listas):
    """"3 (espaço 2, espaço + ponto final 1)": quantas linhas, e quantas de cada conjunto de motivos."""
    contagem = Counter(" + ".join(motivos) for motivos in listas)
    detalhe = ", ".join(f"{motivo} {n}" for motivo, n in sorted(contagem.items(), key=lambda x: (-x[1], x[0])))
    return contagem.total(), f" ({detalhe})" if detalhe else ""


def _resumir(leitos):
    """As duas linhas do resumo: blocos fixos e blocos do dia."""
    blocos = [b for r in leitos for b in r.blocos]
    refeitas, das_refeitas = _por_motivo(motivos for b in blocos for _, _, motivos in b.refeitas)
    listadas, das_listadas = _por_motivo(motivos for r in leitos for _, motivos, _, _ in r.listadas)
    recusadas = sum(len(r.recusadas) for r in leitos)
    print(f"    blocos fixos: {sum(b.iguais for b in blocos) - refeitas} idênticas, {refeitas} em outra forma"
          f"{das_refeitas}, {sum(len(b.diferentes) for b in blocos)} diferentes, "
          f"{sum(len(r.perdidas) for r in leitos)} sem destino")
    print(f"    blocos do dia: {sum(sum(r.do_dia.values()) for r in leitos) - recusadas - listadas} na gramática, "
          f"{recusadas} recusadas, {listadas} listadas{das_listadas}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Confere o leitor e os blocos fixos contra evoluções reais.")
    ap.add_argument("pasta")
    ap.add_argument("--texto", action="store_true", help="mostra o texto das linhas diferentes e recusadas")
    args = ap.parse_args(argv)
    docs = documentos(args.pasta)
    leitos = [r for d in docs for r in d.leitos]
    clinicos = [d for d in docs if d.clinico]
    certo = bool(clinicos) and all(d.certo for d in docs)
    for d in docs:
        if not d.leitos:
            antigo = " (formato antigo: só lista)" if d.clinico and not d.exigido else ""
            print(f"{d.arquivo}: " + ("sem leito de evolução ou admissão" if d.abre else "não abre") + antigo)
            continue
        print(d.arquivo)
        for r in d.leitos:
            _imprimir(r, args.texto)
    for p in pares(leitos):
        print(f"L{p.leito} {p.anterior.data:%d/%m/%y} => {p.seguinte.data:%d/%m/%y} "
              f"({p.anterior.arquivo} => {p.seguinte.arquivo})")
        for nome, iguais, saiu, entrou in p.blocos:
            mudou = [f"{verbo} {_numeros(ns)}" for verbo, ns in (("saiu", saiu), ("entrou", entrou)) if ns]
            print(f"    {nome}: {iguais} iguais" + (f"; {', '.join(mudou)}" if mudou else ""))
    if leitos:
        print("Resumo")
        for nome, do_grupo in (_por_plantao(docs) or {d.arquivo: d.leitos for d in docs}).items():
            if do_grupo:
                print(f"  {nome}")
                _resumir(do_grupo)
        print("  total")
        _resumir(leitos)
    print("Nada para conferir na pasta." if not clinicos else
          "Há bloco fixo diferente, erro de contrato, linha do motor recusada, linha perdida ou evolução sem leitura."
          if not certo else "Blocos fixos iguais e nenhuma linha perdida." if leitos else
          "Só documento de antes de 20/12/2026 sem leito reconhecido: listado, sem linha conferida.")
    return 0 if certo else 1


if __name__ == "__main__":
    sys.exit(main())
