#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
labs.py — lê o laudo de laboratório em PDF por programa (BETA) e monta a seção Laboratório do BRIEFING.

Estado: BETA, para laudo em PDF solto. O leitor calibrado em laudos reais (227, em 12/11/2026) é o do fluxo n8n
(`n8n/exames/ler_laudo.js`), que as skills ler-exames-pelo-n8n e ler-exames-pelo-chrome usam direto do Banco de
Resultados: no plantão, prefira o site. Aqui, o Claude confere o resultado contra o PDF: o que divergir vale o PDF e
vai para o Conferir.

Como lê:
  - `pdftotext -layout`; cada linha que começa com um analito conhecido (LAB_ALIAS) dá um valor: o PRIMEIRO
    número depois do nome (o resto da linha costuma ser a faixa de referência);
  - bloco de "AMOSTRA MAQUINA" (circuito de diálise) é ignorado até a próxima amostra;
  - bloco GASOMETRIA (até a "Data da Coleta" dele): só pH, pCO2, pO2, HCO3, BE-ecf, SO2% e Lac (GASO); Na, K, Hb, Hct,
    Glu e o resto do gasômetro ficam de fora (05/12/2026). Cada gasometria dá uma linha, com o tipo, a data e a hora
    da coleta no rótulo ("Gaso arterial (04/12 22:23): …"); sem a hora no laudo, "?" e aviso. O tipo vem do título do
    laudo; sem ele, pO2 > 60 mmHg = arterial, senão venosa com aviso; sem pO2, a linha sai sem o tipo, com aviso;
  - lactato sérico (fora da gasometria) vai para a linha Outros;
  - bloco do EXAME DE URINA (até a "Data da Coleta" dele) não entra: pH, leucócitos e hemoglobina são da urina
    (05/12/2026: o pH 5,5 da urina do leito 12 entrou como pH da gaso);
  - série `anterior => atual` (HB, HT, PLAQ, LEUCO, UR, CR e Outros): o anterior vem do último valor de cada analito
    em `laboratorio_anterior` (as linhas de Laboratório da evolução anterior, no formato do BRIEFING);
  - analito repetido no laudo com valores diferentes, ou linha de analito sem número: aviso.

Uso:
  python3 gerador/motor/labs.py laudo.pdf [--anterior "HB: 11,2 g/dl | HT: 33 %" ...]
"""
import argparse
import re
import subprocess
import sys
import unicodedata

# nome no laudo (sem acento, maiúsculo, só letras e números) → sigla do BRIEFING
LAB_ALIAS = {
    "HB": "HB", "HGB": "HB", "HEMOGLOBINA": "HB", "HT": "HT", "HCT": "HT", "HEMATOCRITO": "HT",
    "PLAQ": "PLAQ", "PLAQUETAS": "PLAQ", "PLT": "PLAQ", "CONTAGEMDEPLAQUETAS": "PLAQ",
    "LEUCO": "LEUCO", "LEUCOCITOS": "LEUCO", "LEUC": "LEUCO", "LEUCOGRAMA": "LEUCO", "GLOBULOSBRANCOS": "LEUCO",
    "SEGMENTADOS": "SEG", "SEG": "SEG", "NEUTROFILOSSEGMENTADOS": "SEG", "BASTONETES": "BAST", "BAST": "BAST",
    "UR": "UR", "UREIA": "UR", "CR": "CR", "CREATININA": "CR", "CREAT": "CR",
    "NA": "NA", "SODIO": "NA", "K": "K", "POTASSIO": "K", "MG": "MG", "MAGNESIO": "MG",
    "CAI": "CAI", "CALCIOIONICO": "CAI", "CAIONICO": "CAI", "CALCIOIONIZADO": "CAI", "P": "P", "FOSFORO": "P",
    "CALCIO": "CA", "CALCIOTOTAL": "CA", "ALBUMINA": "ALB",  # 22/11/2026: série de cálcio da ficha (labs_72h.py)
    "PH": "pH", "PCO2": "pCO2", "PO2": "pO2", "HCO3": "HCO3", "BICARBONATO": "HCO3", "BE": "BE", "SBE": "BE",
    "EXCESSODEBASE": "BE", "SATO2": "SatO2", "LACTATO": "Lactato", "LAC": "Lactato", "ACIDOLATICO": "Lactato",
    "BEECF": "BE", "SO2": "SatO2",  # nomes do gasômetro (BE-ecf, SO2%), como em n8n/exames/ler_laudo.js
    "PCR": "PCR", "PROTEINACREATIVA": "PCR", "PROTEINACREATIVAPCR": "PCR", "TROPONINA": "Troponina",
    "TROPONINAI": "Troponina", "DDIMERO": "D-dímero", "INR": "INR", "RNI": "INR",
    # os nomes do TTPA no laudo, como em n8n/exames/montar_resposta.js: um exame só
    "TTPA": "TTPA", "TEMPODETROMBOPLASTINAPARCIALATIVADO": "TTPA", "PARCIALATIVADO": "TTPA",
}
UNIDADE = {"HB": "g/dl", "HT": "%", "PLAQ": "/mm3", "LEUCO": "/mm3", "UR": "mg/dl", "CR": "mg/dl"}
# O que sai do bloco GASOMETRIA (docs/BRIEFING.md, linha Gaso, 05/12/2026). Hct, Na, K, Cl, iCa, Glu, TCO2, BE-b, SBC,
# O2Ct, O2Cap, PO2/FIO2, Hb e nCa do gasômetro não entram em linha nenhuma nem disputam com o sérico.
GASO = ("pH", "pCO2", "pO2", "HCO3", "BE", "SatO2", "Lactato")
PO2_ARTERIAL = 60  # mmHg: acima disso, a gasometria sem o tipo no título é arterial
OUTROS = ("PCR", "Troponina", "D-dímero", "INR", "TTPA")
# "Data da Coleta: 04/12/2026 22:23:00" -> "04/12 22:23", o rótulo da linha Gaso (ordem dele, 05/12/2026: "não tire")
COLETA = re.compile(r"(?i)data\s+da\s+coleta\s*:?\s*(\d{2})/(\d{2})(?:/(\d{2,4}))?(?:\s+(\d{2}):(\d{2}))?")
TITULO_GASO = re.compile(r"\s*GASOMETRIA\b")
TITULO_URINA = re.compile(r"\s*(EXAME\s+DE\s+URINA|URINA\b|EAS\b|SUMARIO\s+DE\s+URINA|URO?ANALISE)")
# título de exame do soro sozinho na linha: fecha o bloco GASOMETRIA/URINA aberto (os subtítulos do gasômetro, como
# SERINGA e CALCULADO, não estão aqui)
TITULO_SORO = re.compile(r"\s*(HEMOGRAMA|BIOQUIMICA|COAGULOGRAMA|FUNCAO\s+RENAL|UREIA|CREATININA|SODIO|POTASSIO|"
                         r"MAGNESIO|FOSFORO|CALCIO(\s+IONICO|\s+TOTAL)?|PROTEINA\s+C\s+REATIVA|PCR|TROPONINA\w*|"
                         r"D-?DIMERO|TEMPO\s+DE\s+PROTROMBINA|TTPA|"
                         r"TEMPO\s+DE\s+TROMBOPLASTINA\s+PARCIAL(\s+ATIVADO)?|ALBUMINA)\s*$")
# milhar com ponto (150.000) | decimal com ponto (1.7, 7.31, -2.5: 1 ou 2 casas não é milhar) | inteiro ou vírgula
NUMERO = re.compile(r"(?<![\w,.])((?<!-)[<>]\s*)?(\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+\.\d{1,2}|-?\d+(?:,\d+)?)(?![\w])")
# o nome pode fechar com "%" ("SO2%" do gasômetro = SatO2)
NOME_INICIO = re.compile(r"^\s*([A-Za-zÀ-ú][A-Za-zÀ-ú0-9 .\-()]{0,40}?%?)\s*(?:[:.]{1,}|\s{2,}|\s(?=[<>]?\s*-?\d))")
# resultado em texto: o primeiro número da linha seria o da faixa de referência
RESULTADO_EM_TEXTO = re.compile(r"(?i)\b(hemolis\w*|pendente\w*|n[ãa]o\s+reagente|reagente|coagulad\w*|"
                                r"insuficiente|cancelad\w*|n[ãa]o\s+realizad\w*|inconclusiv\w*|aguardando|"
                                r"em\s+andamento|lip[êe]mic\w*|ict[ée]ric\w*)\b")
# unidade do laudo em outra escala que a UNIDADE fixa do bloco (o valor sairia 10× ou 1000× errado)
OUTRA_ESCALA = {
    "HB": r"g\s*/\s*l\b|mmol", "UR": r"m?mol|[µu]mol|mg\s*/\s*l\b", "CR": r"m?mol|[µu]mol|mg\s*/\s*l\b",
    "PLAQ": r"x\s*10|10\s*\^|10\s*[³3]\s*/|mil\b", "LEUCO": r"x\s*10|10\s*\^|10\s*[³3]\s*/|mil\b",
}


def _br(numero):
    """Decimal com ponto (1.7) vira vírgula (1,7), o padrão do BRIEFING; milhar (150.000) fica."""
    return numero.replace(".", ",") if re.fullmatch(r"-?\d+\.\d{1,2}", numero) else numero


def _sem_zero(sigla, valor):
    """O TTPA sai sem zero à direita (26,00 => 26), como no leitor do site; os outros ficam como no laudo."""
    return re.sub(r",(\d*?)0+$", lambda m: f",{m.group(1)}" if m.group(1) else "", valor) if sigla == "TTPA" else valor


def _chave(nome):
    s = unicodedata.normalize("NFD", nome.upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return LAB_ALIAS.get(re.sub(r"[^A-Z0-9]", "", s))


def texto_do_pdf(caminho):
    return subprocess.run(["pdftotext", "-layout", str(caminho), "-"], capture_output=True, text=True,
                          check=True).stdout


def _rotulo_coleta(c):
    """COLETA achada no laudo -> "04/12 22:23"; sem a hora, "04/12 ?"."""
    return f"{c.group(1)}/{c.group(2)} " + (f"{c.group(4)}:{c.group(5)}" if c.group(4) else "?")


def _ordem(c):
    """COLETA achada no laudo -> chave de ordem no tempo (ano, mês, dia, hora, minuto)."""
    return ((c.group(3) or "")[-2:], c.group(2), c.group(1), c.group(4) or "", c.group(5) or "")


def _tipo_do_titulo(titulo):
    """"arterial" ou "venosa" pelo título do bloco (sem acento, maiúsculo); com os dois nomes ou nenhum, None."""
    arterial, venosa = "ARTERIAL" in titulo, "VENOS" in titulo
    return None if arterial == venosa else "arterial" if arterial else "venosa"


def tipo_gaso(gaso):
    """(tipo, aviso) da gasometria: o título do laudo decide; sem ele, a pO2; sem pO2, tipo None."""
    if gaso["tipo"]:
        return gaso["tipo"], None
    po2 = gaso["valores"].get("pO2")
    quando = gaso["coleta"] or "?"
    if po2 is None:
        return None, (f"lab: gasometria de {quando} sem pO2 e sem o tipo no título do laudo: a linha sai sem "
                      "\"arterial\" ou \"venosa\", ler no PDF")
    if float(po2.strip("<> ").replace(",", ".")) > PO2_ARTERIAL:
        return "arterial", None
    return "venosa", (f"lab: gasometria de {quando} sem o tipo no título do laudo e com pO2 {po2} (até "
                      f"{PO2_ARTERIAL} mmHg): saiu como venosa, conferir")


def extrair(texto):
    """{sigla: valor (texto do laudo)} + avisos. Primeiro número depois do nome do analito. Com gasometria, a chave
    GASO_COLETA leva a data e a hora da coleta dela ("04/12 22:23"; sem a hora no laudo, "04/12 ?"). Um valor por
    sigla: com mais de uma gasometria, fica o da primeira do laudo, com aviso."""
    valores, _, _, avisos, repetidos = _ler(texto)
    return valores, avisos + repetidos


def _ler(texto):
    """(valores, gasometrias, soltos, avisos, repetidos) do laudo.

    gasometrias = [{tipo, coleta, valores}], uma por bloco GASOMETRIA, na ordem da coleta; sem bloco, os itens de gaso
    soltos no texto são uma quando há pH, pCO2 ou pO2 entre eles. soltos = itens de GASO fora de bloco. repetidos =
    avisos de sigla com valores diferentes em blocos diferentes: valem para `valores`, que guarda um só."""
    valores, avisos, repetidos, ignorar = {}, [], [], False
    bloco, lidos, fora = None, 0, []
    gasos, soltos = [], {}
    data_antes = False                     # o bloco aberto teve a "Data da Coleta" antes dos valores
    topo, datas, leu = None, set(), False  # "Data da Coleta" antes de tudo; todas as datas; já leu algum analito
    for linha in texto.splitlines():
        sem = unicodedata.normalize("NFD", linha.upper())
        sem = "".join(c for c in sem if unicodedata.category(c) != "Mn")
        if "AMOSTRA" in sem:
            ignorar = "MAQUINA" in sem
            continue
        if ignorar:
            continue
        # blocos GASOMETRIA e EXAME DE URINA: do título (no começo da linha) até a 1ª "Data da Coleta" depois de algum
        # valor dele (a data pode vir antes dos valores, conforme o laboratório; a de antes também é a dele)
        if TITULO_GASO.match(sem):
            bloco, lidos, fora, data_antes = "gaso", 0, [], False
            gasos.append({"tipo": _tipo_do_titulo(sem), "coleta": None, "valores": {}, "ordem": ()})
        elif TITULO_URINA.match(sem):
            bloco, lidos, fora, data_antes = "urina", 0, [], False
        elif bloco and TITULO_SORO.match(sem):  # começou outro exame: o que o gasômetro tinha a mais fica de fora
            if bloco == "gaso" and not lidos:   # "GASOMETRIA" só citada (lista do pedido): não conta como bloco
                gasos.pop()
            bloco, fora = None, []
            continue
        elif "DATA DA COLETA" in sem:
            c = COLETA.search(linha)
            datas.add(_ordem(c) if c else None)
            if not bloco and not leu:
                topo = topo or c
            if bloco == "gaso" and c and not gasos[-1]["coleta"]:
                gasos[-1].update(coleta=_rotulo_coleta(c), ordem=_ordem(c))
            if bloco and lidos:
                if data_antes and fora:  # a data deste fim pode ser do exame seguinte, sem título no laudo
                    nome = "GASOMETRIA" if bloco == "gaso" else "do EXAME DE URINA"
                    avisos.append(f"lab: bloco {nome} com a \"Data da Coleta\" antes dos valores e sem o título do "
                                  f"exame seguinte; ficaram de fora {', '.join(dict.fromkeys(fora))}: ler no PDF")
                bloco, fora = None, []
            elif bloco:
                data_antes = True
        m = NOME_INICIO.match(linha)
        if not m:
            continue
        sigla = _chave(m.group(1))
        if not sigla:
            continue
        leu = True
        if bloco:
            lidos += 1
            if bloco == "urina" or sigla not in GASO:
                fora.append(sigla)
                continue
        em_texto = RESULTADO_EM_TEXTO.search(linha, m.end())
        if em_texto:
            avisos.append(f"lab: {sigla} com resultado em texto (\"{em_texto.group(0)}\"): sem valor, ler no PDF")
            continue
        num = NUMERO.search(linha, m.end())
        if not num:
            avisos.append(f"lab: {sigla} sem número legível na linha \"{linha.strip()[:60]}\"")
            continue
        valor = ((num.group(1) or "").replace(" ", "") + " " if num.group(1) else "") + _br(num.group(2))
        valor = _sem_zero(sigla, valor.strip())
        resto = linha[num.end():].lstrip()
        if sigla in OUTRA_ESCALA and re.match(OUTRA_ESCALA[sigla], resto, re.I):
            avisos.append(f"lab: {sigla} {valor} com unidade \"{resto.split('  ')[0].strip()}\" no laudo (o bloco "
                          f"escreve {UNIDADE[sigla]}): sem valor, ler no PDF")
            continue
        origem = valores  # onde a sigla não pode se repetir: a própria gasometria, os itens de gaso soltos ou o soro
        if sigla in GASO:
            origem = gasos[-1]["valores"] if bloco == "gaso" else soltos
        if sigla in origem and origem[sigla] != valor:
            avisos.append(f"lab: {sigla} aparece com {origem[sigla]} e {valor} no laudo — ficou o primeiro")
            continue
        origem[sigla] = valor
        if valores.setdefault(sigla, valor) != valor:
            repetidos.append(f"lab: {sigla} aparece com {valores[sigla]} e {valor} no laudo — ficou o primeiro")
    if bloco and fora:  # bloco sem "Data da Coleta" depois dos valores: o que veio depois dele pode ser do soro
        nome = "GASOMETRIA" if bloco == "gaso" else "do EXAME DE URINA"
        avisos.append(f"lab: bloco {nome} sem \"Data da Coleta\" depois dos valores; ficaram de fora "
                      f"{', '.join(dict.fromkeys(fora))}: ler no PDF")
    gasos = [g for g in gasos if g["valores"]]
    if not gasos and soltos.keys() & {"pH", "pCO2", "pO2"}:  # sem o título; HCO3 e lactato há também no soro
        gasos, soltos = [{"tipo": None, "coleta": None, "valores": soltos, "ordem": ()}], {}
    avulsos = [f"{k} {v}" for k, v in soltos.items() if k != "Lactato"]
    if avulsos:
        avisos.append(f"lab: {', '.join(avulsos)} fora do bloco GASOMETRIA: não entra em linha nenhuma, ler no PDF")
    for g in gasos:
        if not g["coleta"] and topo and len(datas) == 1:  # uma data só no laudo, no topo: é a dela
            g.update(coleta=_rotulo_coleta(topo), ordem=_ordem(topo))
            avisos.append(f"lab: gasometria sem \"Data da Coleta\" própria; o rótulo usa a do topo do laudo "
                          f"({g['coleta']}): conferir no PDF")
        if "?" in (g["coleta"] or "?"):
            avisos.append("lab: gasometria sem a hora da coleta no laudo: o rótulo sai "
                          f"\"({g['coleta'] or '?'})\", ler no PDF")
    if gasos and gasos[0]["coleta"]:
        valores["GASO_COLETA"] = gasos[0]["coleta"]
    if all(g["ordem"] for g in gasos):
        gasos.sort(key=lambda g: g["ordem"])
    return valores, gasos, soltos, avisos, repetidos


def anteriores(linhas):
    """Último valor de cada analito nas linhas de Laboratório da evolução anterior. O lactato é o sérico, da linha
    Outros: o da gasometria não é o anterior dele."""
    ant = {}
    for linha in (x for item in linhas or [] for x in item.splitlines()):  # as linhas podem vir juntas num texto só
        itens, da_gaso = re.subn(r"^\s*Gaso\b[^:(]*(?:\([^)]*\))?\s*:\s*", "", linha)
        itens = re.sub(r"^\s*Outros\s*:\s*", "", itens)
        for parte in re.split(r"\s\|\s|\s/\s", itens):
            m = re.match(r"^\s*([A-Za-zÀ-ú0-9\-]+)\s*:?\s*(.+)$", parte.strip())
            if not m:
                continue
            sigla = _chave(m.group(1)) or (m.group(1) if m.group(1) in UNIDADE.values() else None)
            serie = m.group(2).split("(")[0].replace("=>", "->")  # a seta "=>" não é sinal de maior
            nums = NUMERO.findall(serie)
            if sigla and nums and not (da_gaso and sigla == "Lactato"):
                ult = nums[-1]
                ant[sigla] = _sem_zero(sigla, ((ult[0] or "").replace(" ", "") + " " if ult[0] else "") + _br(ult[1]))
    return ant


def montar(valores, ant=None, gasos=(), lactato=None):
    """Linhas no formato do BRIEFING, com série anterior => atual onde houver anterior. UR e CR numa linha; os
    eletrólitos na de baixo, só com o valor atual. `gasos` = gasometrias do _ler; `lactato` = o sérico."""
    ant = ant or {}
    serie = lambda k, v: f"{ant[k]} => {v}" if ant.get(k) else v

    def s(k):
        return f"{k}: {serie(k, valores[k])} {UNIDADE[k]}" if k in valores else None
    linhas = []

    def linha(itens, sep=" | ", rotulo=""):
        itens = [x for x in itens if x]
        if itens:
            linhas.append(rotulo + sep.join(itens))
    linha([s("HB"), s("HT"), s("PLAQ")])
    if "LEUCO" in valores:
        dif = f" (seg {valores['SEG']}% / bast {valores['BAST']}%)" if "SEG" in valores and "BAST" in valores else ""
        linhas.append(s("LEUCO") + dif)
    linha([s("UR"), s("CR")])
    linha([f"{k}: {valores[k]}" for k in ("NA", "K", "MG", "CAI", "P") if k in valores])
    for g in gasos:  # tipo, data e hora da coleta no rótulo; sem fonte, "?"
        tipo = tipo_gaso(g)[0]
        linha([f"{k} {g['valores'][k]}" for k in GASO if k in g["valores"]], " / ",
              f"Gaso{' ' + tipo if tipo else ''} ({g['coleta'] or '?'}): ")
    outros = {k: valores[k] for k in OUTROS if k in valores}
    if lactato:
        outros["Lactato"] = lactato
    linha([f"{k} {serie(k, v)}{' s' if k == 'TTPA' else ''}" for k, v in outros.items()], " / ", "Outros: ")
    return linhas


def ler_laudo(texto, laboratorio_anterior=None):
    """(linhas de Laboratório, avisos) a partir do texto do laudo."""
    valores, gasos, soltos, avisos, _ = _ler(texto)
    if not valores:
        avisos.append("lab: nenhum analito reconhecido — layout novo, ler o PDF na mão e calibrar labs.py")
    avisos += [aviso for _, aviso in map(tipo_gaso, gasos) if aviso]
    return montar(valores, anteriores(laboratorio_anterior), gasos, soltos.get("Lactato")), avisos


def main():
    ap = argparse.ArgumentParser(description="Lê laudo de laboratório (PDF ou .txt) — BETA")
    ap.add_argument("laudo")
    ap.add_argument("--anterior", nargs="*", default=[], help="linhas de Laboratório da evolução anterior")
    a = ap.parse_args()
    texto = texto_do_pdf(a.laudo) if a.laudo.lower().endswith(".pdf") else open(a.laudo, encoding="utf-8").read()
    linhas, avisos = ler_laudo(texto, a.anterior)
    print("\n".join(linhas))
    for av in avisos:
        print("aviso: " + av, file=sys.stderr)


if __name__ == "__main__":
    main()
