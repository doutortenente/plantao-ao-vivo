#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
conferir_real.py — confere o leitor, os blocos fixos e a gramática contra evoluções e admissões reais, que ficam fora do
repositório. Percorre a pasta (a árvore do plantão: inputs, outputs e a subpasta do turno seguinte) e, em cada .docx ou
.txt de evolução ou admissão, leito a leito:

  1. blocos fixos: lê (evolucao_anterior), passa para o contrato, confere a estrutura (contrato.py), escreve de volta
     (motor.fixos) e compara com o texto de origem, linha a linha. A linha que só muda no ponto final, no espaço, na
     ordem do título, na grafia do dia de UTI ("03°") ou no D que o motor acrescenta ao antibiótico volta igual, mas é
     listada à parte, com o motivo. O recuo da linha não conta. O D que a origem traz tem de ser o do motor;
  2. conservação: toda linha com texto está num campo lido, num aviso do leitor, no que o motor escreveu de volta ou
     numa seção que se refaz a cada plantão (sinais vitais, eventos, chegada na admissão, CLCR). Leito em que o leitor
     não reconhece bloco nenhum: todas as linhas ficam sem destino;
  3. blocos do dia: cada linha contra a gramática (gramatica.py). Sinais vitais + balanço e laboratório são texto do
     motor, e linha recusada ali é erro. Exame físico, eventos, impressão e plano são texto dele: a linha em outra forma
     é listada com o motivo;
  4. evolução anterior e seguinte do mesmo leito na pasta: o que mudou nos blocos fixos, fora o dia de UTI e o D do
     antibiótico. É edição dele: lista, sem falhar.

A tela traz só arquivo, leito, bloco e número da linha (a do arquivo, com as vazias); `--texto` mostra as linhas. No fim,
o resumo em números, por arquivo e no total.
Código de saída: 0 = nenhuma linha se perde e, nos documentos de 20/12/2026 em diante, os blocos fixos voltam iguais e
dentro do contrato, e a gramática aceita as linhas do motor; 1 = o contrário, documento dessa data em diante sem bloco
fixo, ou nada para conferir. Documento anterior a essa data está no formato antigo: a diferença é só listada. Sem data
legível no título, vale a do nome do arquivo ou da pasta mais próxima ("20-12-26-..."); sem nenhuma, o documento é novo.

Uso: python3 gerador/conferir_real.py <pasta> [--texto]
"""
import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

import contrato
import evolucao_anterior
import gramatica
import motor
from motor import fixos

FORMATO_DESDE = date(2026, 12, 20)
FIXOS = ("cabeçalho", "abertura", "antecedentes", "dispositivos", "uso", "exames complementares")
REFEITOS_NO_DIA = ("sinais vitais e balanço", "eventos", "chegada")  # o leitor larga de propósito
CAMPOS_FIXOS = [c for c in evolucao_anterior.NO_CONTRATO if c not in ("exame_fisico", "plano_anterior")] + ["fontes"]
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


# ── o texto de origem, por seção ─────────────────────────────────────────────
def _secoes(linhas, inicio, fim, admissao):
    """({seção: [(número, texto)]}, títulos) do leito: as linhas com texto, na seção em que estão no arquivo."""
    secoes, titulos, atual = {"cabeçalho": [(inicio + 1, linhas[inicio])]}, {}, "cabeçalho"
    for i in range(inicio + 1, fim):
        linha = linhas[i].strip()
        if not any(c.isalnum() for c in linha):
            continue
        aberta = gramatica.secao(linha)
        if aberta:
            atual = "chegada" if admissao and aberta == "sinais vitais e balanço" else aberta
            titulos[atual] = (i + 1, linha)
            continue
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


def _perdidas(secoes, lido, avisos, blocos):
    """As linhas que não estão em campo lido, em aviso, no que voltou igual nem no que se refaz a cada plantão."""
    lidas = {fixos.sem_tipografia(x) for campo, v in lido.items() if campo != "linhas_da_fonte" for x in _textos(v)}
    voltaram = {n for b in blocos for n, _ in secoes.get(b.nome, [])} - {n for b in blocos for n, _ in b.diferentes}
    com_outro_d = {_refeita(x) for b in blocos for x in b.sobras}  # lida, com o D que o motor contou
    avisos = " ".join(" ".join(a.split()) for a in avisos)
    perdidas = []
    for secao, linhas in secoes.items():
        for n, texto in linhas:
            limpa = fixos.sem_tipografia(texto)
            sem_numero = evolucao_anterior.NUMERO_DA_LISTA.sub("", limpa)
            if not (secao in REFEITOS_NO_DIA or n in voltaram or limpa in lidas or sem_numero in lidas
                    or _refeita(texto) in com_outro_d
                    or limpa in avisos or limpa.startswith("CLCR (Cockcroft-Gault):")
                    or secao == "cabeçalho" and _do_cabecalho(limpa, lido)):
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
    if any(lido[c] for c in (*evolucao_anterior.LISTAS, "uso")):
        perdidas = _perdidas(secoes, lido, avisos, blocos)
    else:
        perdidas = sorted(x for ls in secoes.values() for x in ls if x[0] != inicio + 1)
    return (Leito(arquivo, numero, lido["documento"], data, origem, blocos, perdidas,
                  *_do_dia(secoes, titulos), _contrato(plantao) if compara else []),
            any(lido[c] for c in ("problemas", "dispositivos", "uso", "exame_fisico", "plano_anterior")))


def _do_arquivo(arquivo, nome):
    """Os leitos de um arquivo, todos os que têm cabeçalho; [] quando nenhum deles é evolução nem admissão."""
    linhas = evolucao_anterior.linhas_do_arquivo(arquivo)
    inicios = evolucao_anterior.cabecalhos(linhas)[0]
    lidos = [_do_leito(linhas, i, fim, numero, nome, _data_do_nome(arquivo))
             for (i, numero, _), fim in zip(inicios, [x[0] for x in inicios[1:]] + [len(linhas)])]
    return [leito for leito, _ in lidos] if any(clinico for _, clinico in lidos) else []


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


def _pares(leitos):
    """Cada documento com o do dia anterior mais parecido com ele, no mesmo leito e com o mesmo nome."""
    pares = []
    com_fixos = [r for r in leitos if r.tem_fixos and r.data]
    for seguinte in com_fixos:
        paciente = fixos.sem_tipografia(seguinte.origem["cabeçalho"][0][1])
        antes = [r for r in com_fixos if r.data < seguinte.data
                 and fixos.sem_tipografia(r.origem["cabeçalho"][0][1]) == paciente]
        if antes:
            vespera = max(r.data for r in antes)
            candidatos = [Par(seguinte.leito, r, seguinte, _mudancas(r, seguinte)) for r in antes if r.data == vespera]
            pares.append(min(candidatos, key=lambda p: sum(len(s) + len(e) for _, _, s, e in p.blocos)))
    return pares


# ── a pasta ──────────────────────────────────────────────────────────────────
def _arquivos(pasta):
    pasta = Path(pasta)
    return [(x, x.relative_to(pasta).as_posix()) for x in sorted(pasta.rglob("*"))
            if x.is_file() and x.suffix.lower() in (".docx", ".txt") and not x.name.startswith(("~$", "."))]


def conferir(pasta):
    """([Leito] de todos os arquivos da pasta, [Par] de evoluções seguidas)."""
    leitos = [r for arquivo, nome in _arquivos(pasta) for r in _do_arquivo(arquivo, nome)]
    return leitos, _pares(leitos)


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
    leitos, pares = conferir(args.pasta)
    certo = bool(leitos)
    for _, nome in _arquivos(args.pasta):
        do_arquivo = [r for r in leitos if r.arquivo == nome]
        if not do_arquivo:
            print(f"{nome}: sem leito de evolução ou admissão")
            certo = certo and not re.search(r"evolu|admiss", Path(nome).name, re.I)
            continue
        print(nome)
        for r in do_arquivo:
            _imprimir(r, args.texto)
            certo = certo and r.certo
    for p in pares:
        print(f"L{p.leito} {p.anterior.data:%d/%m/%y} => {p.seguinte.data:%d/%m/%y} "
              f"({p.anterior.arquivo} => {p.seguinte.arquivo})")
        for nome, iguais, saiu, entrou in p.blocos:
            mudou = [f"{verbo} {_numeros(ns)}" for verbo, ns in (("saiu", saiu), ("entrou", entrou)) if ns]
            print(f"    {nome}: {iguais} iguais" + (f"; {', '.join(mudou)}" if mudou else ""))
    if leitos:
        print("Resumo")
        for nome in dict.fromkeys(r.arquivo for r in leitos):
            print(f"  {nome}")
            _resumir([r for r in leitos if r.arquivo == nome])
        print("  total")
        _resumir(leitos)
    print("Blocos fixos iguais e nenhuma linha perdida." if certo else
          "Nada para conferir na pasta." if not leitos else
          "Há bloco fixo diferente, erro de contrato, linha do motor recusada, linha perdida ou evolução sem leitura.")
    return 0 if certo else 1


if __name__ == "__main__":
    sys.exit(main())
