#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
labs.py — lê o laudo de laboratório em PDF por programa (BETA) e monta a seção Laboratório do BRIEFING.

Estado: BETA, para laudo em PDF solto. O leitor calibrado em laudos reais (227, em 12/11/2026) é o do fluxo n8n
(`n8n/exames/ler_laudo.js`), que as skills exames-lab e exames-navegador usam direto do Banco de Resultados: no plantão,
prefira o site. Aqui, o Claude confere o resultado contra o PDF: o que divergir vale o PDF e vai para o Conferir.

Como lê:
  - `pdftotext -layout`; cada linha que começa com um analito conhecido (LAB_ALIAS) dá um valor: o PRIMEIRO
    número depois do nome (o resto da linha costuma ser a faixa de referência);
  - bloco de "AMOSTRA MAQUINA" (circuito de diálise) é ignorado até a próxima amostra;
  - bloco GASOMETRIA (até a "Data da Coleta" dele): só pH, pCO2, pO2, HCO3, BE-ecf, SO2% e Lac (GASO); Na, K, Hb, Hct,
    Glu e o resto do gasômetro ficam de fora (05/12/2026). A linha Gaso leva no rótulo a data e a hora da coleta
    ("Gaso (04/12 22:23): …"); sem a hora no laudo, "?" e aviso;
  - bloco do EXAME DE URINA (até a "Data da Coleta" dele) não entra: pH, leucócitos e hemoglobina são da urina
    (05/12/2026: o pH 5,5 da urina do leito 12 entrou como pH da gaso);
  - série `anterior => atual`: o anterior vem do último valor de cada analito em `laboratorio_anterior`
    (as linhas de Laboratório da evolução anterior, no formato do BRIEFING);
  - analito repetido no laudo com valores diferentes, ou linha de analito sem número: aviso.

Uso:
  python3 skills/sasi-ingest-export/scripts/labs.py laudo.pdf [--anterior "HB: 11,2 g/dl | HT: 33 %" ...]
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
}
UNIDADE = {"HB": "g/dl", "HT": "%", "PLAQ": "/mm3", "LEUCO": "/mm3", "UR": "mg/dl", "CR": "mg/dl"}
# O que sai do bloco GASOMETRIA (docs/BRIEFING.md, linha Gaso, 05/12/2026). Hct, Na, K, Cl, iCa, Glu, TCO2, BE-b, SBC,
# O2Ct, O2Cap, PO2/FIO2, Hb e nCa do gasômetro não entram em linha nenhuma nem disputam com o sérico.
GASO = ("pH", "pCO2", "pO2", "HCO3", "BE", "SatO2", "Lactato")
# "Data da Coleta: 04/12/2026 22:23:00" -> "04/12 22:23", o rótulo da linha Gaso (ordem dele, 05/12/2026: "não tire")
COLETA = re.compile(r"(?i)data\s+da\s+coleta\s*:?\s*(\d{2})/(\d{2})(?:/\d{2,4})?(?:\s+(\d{2}):(\d{2}))?")
TITULO_GASO = re.compile(r"\s*GASOMETRIA\b")
TITULO_URINA = re.compile(r"\s*(EXAME\s+DE\s+URINA|URINA\b|EAS\b|SUMARIO\s+DE\s+URINA|URO?ANALISE)")
# título de exame do soro sozinho na linha: fecha o bloco GASOMETRIA/URINA aberto (os subtítulos do gasômetro, como
# SERINGA e CALCULADO, não estão aqui)
TITULO_SORO = re.compile(r"\s*(HEMOGRAMA|BIOQUIMICA|COAGULOGRAMA|FUNCAO\s+RENAL|UREIA|CREATININA|SODIO|POTASSIO|"
                         r"MAGNESIO|FOSFORO|CALCIO(\s+IONICO|\s+TOTAL)?|PROTEINA\s+C\s+REATIVA|PCR|TROPONINA\w*|"
                         r"D-?DIMERO|TEMPO\s+DE\s+PROTROMBINA|TTPA|ALBUMINA)\s*$")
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


def _chave(nome):
    s = unicodedata.normalize("NFD", nome.upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return LAB_ALIAS.get(re.sub(r"[^A-Z0-9]", "", s))


def texto_do_pdf(caminho):
    return subprocess.run(["pdftotext", "-layout", str(caminho), "-"], capture_output=True, text=True,
                          check=True).stdout


def extrair(texto):
    """{sigla: valor (texto do laudo)} + avisos. Primeiro número depois do nome do analito. Com gasometria, a chave
    GASO_COLETA leva a data e a hora da coleta dela ("04/12 22:23"; sem a hora no laudo, "04/12 ?")."""
    valores, avisos, ignorar = {}, [], False
    bloco, lidos, fora, blocos_gaso = None, 0, [], 0
    data_antes = False                     # o bloco aberto teve a "Data da Coleta" antes dos valores
    ultima_coleta, coleta_antes_gaso, datas_depois_gaso = None, None, 0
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
            blocos_gaso += 1
            if blocos_gaso == 1:
                coleta_antes_gaso, datas_depois_gaso = ultima_coleta, 0
        elif TITULO_URINA.match(sem):
            bloco, lidos, fora, data_antes = "urina", 0, [], False
        elif bloco and TITULO_SORO.match(sem):  # começou outro exame: o que o gasômetro tinha a mais fica de fora
            if bloco == "gaso" and not lidos:   # "GASOMETRIA" só citada (lista do pedido): não conta como bloco
                blocos_gaso -= 1
            bloco, fora = None, []
            continue
        elif "DATA DA COLETA" in sem:
            c = COLETA.search(linha)
            ultima_coleta = c or ultima_coleta
            if blocos_gaso == 1:
                datas_depois_gaso += 1
            if bloco == "gaso" and c and blocos_gaso == 1 and "GASO_COLETA" not in valores:  # a do 1º bloco: os
                hora = f"{c.group(3)}:{c.group(4)}" if c.group(3) else "?"               # valores dele ficam
                valores["GASO_COLETA"] = f"{c.group(1)}/{c.group(2)} {hora}"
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
        valor = valor.strip()
        resto = linha[num.end():].lstrip()
        if sigla in OUTRA_ESCALA and re.match(OUTRA_ESCALA[sigla], resto, re.I):
            avisos.append(f"lab: {sigla} {valor} com unidade \"{resto.split('  ')[0].strip()}\" no laudo (o bloco "
                          f"escreve {UNIDADE[sigla]}): sem valor, ler no PDF")
            continue
        if sigla in valores and valores[sigla] != valor:
            avisos.append(f"lab: {sigla} aparece com {valores[sigla]} e {valor} no laudo — ficou o primeiro")
            continue
        valores[sigla] = valor
    if bloco and fora:  # bloco sem "Data da Coleta" depois dos valores: o que veio depois dele pode ser do soro
        nome = "GASOMETRIA" if bloco == "gaso" else "do EXAME DE URINA"
        avisos.append(f"lab: bloco {nome} sem \"Data da Coleta\" depois dos valores; ficaram de fora "
                      f"{', '.join(dict.fromkeys(fora))}: ler no PDF")
    if (any(k in valores for k in GASO) and "GASO_COLETA" not in valores and coleta_antes_gaso
            and not datas_depois_gaso):  # uma "Data da Coleta" só, no topo do laudo: é a da gaso também
        c = coleta_antes_gaso
        hora = f"{c.group(3)}:{c.group(4)}" if c.group(3) else "?"
        valores["GASO_COLETA"] = f"{c.group(1)}/{c.group(2)} {hora}"
        avisos.append(f"lab: gasometria sem \"Data da Coleta\" própria; o rótulo usa a do topo do laudo "
                      f"({valores['GASO_COLETA']}): conferir no PDF")
    if any(k in valores for k in GASO) and "?" in valores.get("GASO_COLETA", "?"):
        avisos.append("lab: gasometria sem a hora da coleta no laudo: o rótulo sai \"Gaso (?)\", ler no PDF")
    return valores, avisos


def anteriores(linhas):
    """Último valor de cada analito nas linhas de Laboratório da evolução anterior."""
    ant = {}
    for linha in linhas or []:
        for parte in re.split(r"\s\|\s|\s/\s", re.sub(r"^\s*Gaso\b[^:(]*(?:\([^)]*\))?\s*:\s*", "", linha)):
            m = re.match(r"^\s*([A-Za-zÀ-ú0-9\-]+)\s*:?\s*(.+)$", parte.strip())
            if not m:
                continue
            sigla = _chave(m.group(1)) or (m.group(1) if m.group(1) in UNIDADE.values() else None)
            serie = m.group(2).split("(")[0].replace("=>", "->")  # a seta "=>" não é sinal de maior
            nums = NUMERO.findall(serie)
            if sigla and nums:
                ult = nums[-1]
                ant[sigla] = ((ult[0] or "").replace(" ", "") + " " if ult[0] else "") + _br(ult[1])
    return ant


def montar(valores, ant=None):
    """Linhas no formato do BRIEFING §1, com série anterior => atual onde houver anterior. UR e CR seriais na mesma
    linha dos eletrólitos, e eletrólitos só com o valor atual (pedido de 02/11/2026)."""
    ant = ant or {}

    def s(k):
        if k not in valores:
            return None
        v = valores[k] if k not in ant or ant[k] == "" else f"{ant[k]} => {valores[k]}"
        return f"{k}: {v}" + (f" {UNIDADE[k]}" if k in UNIDADE else "")
    linhas = []
    grupo = [x for x in (s("HB"), s("HT"), s("PLAQ")) if x]
    if grupo:
        linhas.append(" | ".join(grupo))
    if "LEUCO" in valores:
        dif = f" (seg {valores['SEG']} % / bast {valores['BAST']} %)" if "SEG" in valores and "BAST" in valores else ""
        linhas.append(s("LEUCO") + dif)
    atual = lambda k: f"{k}: {valores[k]}" if k in valores else None  # eletrólito: sem série
    grupo = [x for x in [s("UR"), s("CR")] + [atual(k) for k in ("NA", "K", "MG", "CAI", "P")] if x]
    if grupo:
        linhas.append(" | ".join(grupo))
    gaso = [f"{k} {valores[k]}" for k in GASO if k in valores]
    if gaso:  # data e hora da coleta no rótulo, sempre (05/12/2026); sem fonte, "?"
        linhas.append(f"Gaso ({valores.get('GASO_COLETA') or '?'}): " + " / ".join(gaso))
    outros = [f"{k} {valores[k]}" for k in ("PCR", "Troponina", "D-dímero", "INR") if k in valores]
    if outros:
        linhas.append("Outros: " + " / ".join(outros))
    return linhas


def ler_laudo(texto, laboratorio_anterior=None):
    """(linhas de Laboratório, avisos) a partir do texto do laudo."""
    valores, avisos = extrair(texto)
    if not valores:
        avisos.append("lab: nenhum analito reconhecido — layout novo, ler o PDF na mão e calibrar labs.py")
    return montar(valores, anteriores(laboratorio_anterior)), avisos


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
