# -*- coding: utf-8 -*-
"""
gramatica.py — a forma de cada linha da evolução (docs/BRIEFING.md, as doze partes), em expressões, na ordem das seções.

  fora_da_forma(texto) -> [erros]: o texto de um leito contra a gramática inteira, com as linhas obrigatórias
  recusadas(secao, linhas) -> [(índice, motivo)]: as linhas de uma seção, com o título na frente, que a gramática não
      aceita. Motivo: "título", "forma" (nenhuma linha-padrão da seção) ou "ordem" (linha-padrão fora do lugar ou
      repetida). Linha que falta não conta
  listadas(secao, linhas) -> [(índice, [motivos])]: as mesmas linhas de uma seção de texto livre (TEXTO_LIVRE), com o
      motivo nas palavras fixas de `_motivos`
  secao(linha) -> a seção que o título abre, em qualquer grafia dele ("Exame Físico Geral:"), ou None

O que o pipeline escreve passa inteiro. Na evolução dele, DO_MOTOR passa inteiro, e TEXTO_LIVRE é o texto dele: a linha
em outra forma é só listada.

Quem usa: tests/test_evolucao_completa.py e gerador/conferir_real.py.
"""
import re
import unicodedata

N = r"\d+(?:\.\d{3})*(?:,\d+)?"           # 88 · 1.450 · 38,2
DATA = r"\d{2}/\d{2}/\d{2}"
SERIE = rf"{N}(?: => {N})*"
FLAG = rf"(?: \[\d+x [<>] {N}\])*"
ATB = rf"[^()+]+(?: \+ [^()+]+)* \(D\d+, I: {DATA} - Atual\)"
SITIO_E_DATA = rf"(?:[^()]+ - )?{DATA}"


def vital(nome, unidade):
    return rf"{nome}: {N} - {N} {unidade}{FLAG}"


ROTULOS_DO_EXAME = ("Pele e mucosas", "Sistema Nervoso Central", "Sistema CardioVascular", "Sistema Respiratório",
                    "Sistema Digestório", r"MMSS \| MMII")
PROFILAXIAS = r"Profilaxias: TEV: .+; LAMG: .+; cabeceira \d+º"

# as seções do dia: as que o motor escreve e as de texto livre
DO_MOTOR = ("sinais vitais e balanço", "laboratório")
TEXTO_LIVRE = ("exame físico", "eventos", "impressão", "plano")

# Cada seção: nome, título (None = sem título) e as linhas-padrão na ordem, (expressão, mínimo, máximo).
VARIAS = 99
GRAMATICA = [
    ("cabeçalho", None, [(r"\d{2} - [^a-z]+", 1, 1), (rf"EVOLUÇÃO (?:DIURNA|NOTURNA) UTI \d+ {DATA}", 1, 1)]),
    ("abertura", None, [(r"Paciente de \d+ anos, em \d+º dia de (?:re-?)?internação em .+ por quadro de:", 1, 1),
                        (r"\d+\. .+|   => .+", 1, VARIAS)]),
    ("antecedentes", None, [(r"(?:HMA|HPMA|HAP|História da Moléstia Atual \(HMA\)|Admissão|Readmissão): .+", 0, VARIAS),
                            (r"(?:AP|Antecedentes): .+", 0, VARIAS),
                            (rf"Peso: {N} kg(?: \| Altura: {N} cm)?", 0, 1),
                            (r"(?:MUC|Medica\w+ de uso domiciliar): .+", 0, VARIAS), (r"Alergias: .+", 1, 1)]),
    ("dispositivos", "Dispositivos:", [
        (rf"{nome} - (?:Não\.|Sim \({SITIO_E_DATA}\)|Não \((?:[^()]+ - )?\d{{2}}/\d{{2}}(?:/\d{{2}})? a {DATA}\))"
         rf"(?: => .+ \({DATA}\))?", 1, 1) for nome in ("IOT", "CVC", "Cateter arterial", "SVD", "SN[EG](?:/SNG)?")]
     + [(r".+", 0, VARIAS)]),
    ("uso", "Uso:", [(r"Drogas Vasoativas: (?:Não\.|[^\d()]+)", 1, 1), (r"Sedação: (?:Não\.|[^\d()]+)", 1, 1),
                     (rf"Antibióticos: (?:Não\.|Sim - {ATB}(?: \+ {ATB})*)", 1, 1),
                     (rf"   => Prévios: .+ \({DATA} (?:a {DATA}|Apenas)\)", 0, 1),
                     (r"NPT: (?:Não|Sim)\.", 1, 1), (r"TNE: (?:Não|Sim)\.", 1, 1),
                     (rf"Hemocomponentes: .+ \({DATA}\)", 0, 1)]),
    ("exames complementares", "Exames Complementares:", [(rf"- [^:]+ \({DATA}\): .+|   => .+|[^:]+:", 1, VARIAS)]),
    ("sinais vitais e balanço", r"Sinais vitais(?: \d\d - \d\d h)? \+ balanço (?:24 h|\d\d - \d\d h):", [
        (vital("PAS", "mmHg"), 1, 1), (vital("PAD", "mmHg"), 1, 1), (vital("PAM", "mmHg"), 1, 1),
        (vital("FC", "bpm"), 1, 1), (vital("FR", "rpm"), 1, 1), (rf"SpO2: {N} - {N} %(?: \([^)]+\))?{FLAG}", 1, 1),
        (vital("TAX", "ºC"), 1, 1), (rf"Dx: {N}(?: / {N})* mg/dl{FLAG}", 1, 1), (r"Sup O2: .+", 0, 1),
        (r"Dieta: .+", 1, 1), (r"Evacuação: .+", 1, 1),
        (rf"Diurese: {N} ml(?: \| Débito urinário: {N} ml/kg/h em \d+ h(?: \[KDIGO \d pelo débito\])?)?", 1, 1),
        (rf"[^:]+: {N} ml", 0, VARIAS), (rf"BH: [+-] {N} ml", 1, 1), (r"Infusões:", 0, 1),
        (rf"-- [^:\d]+: {SERIE} (?:mcg/kg/min|mcg/min|mcg/kg/h|mg/kg/h|UI/min|ml/h)", 0, VARIAS)]),
    ("laboratório", "Laboratório:", [
        (rf"HB: {SERIE} g/dl \| HT: {SERIE} % \| PLAQ: {SERIE} /mm3", 1, 1),
        (rf"LEUCO: {SERIE} /mm3(?: \(seg {N}% / bast {N}%\))?", 1, 1),
        (rf"UR: {SERIE} mg/dl \| CR: {SERIE} mg/dl", 1, 1),
        (rf"(?:NA|K|MG|CAI|P): {N}(?: \| (?:NA|K|MG|CAI|P): {N})*", 1, 1),
        (rf"Gaso (?:arterial|venosa) \(\d{{2}}/\d{{2}} \d{{2}}:\d{{2}}\): pH {N} / pCO2 {N} / pO2 {N} / HCO3 {N} / "
         rf"BE -?{N} / SatO2 {N} / Lactato {N}", 0, VARIAS),
        (r"Outros: .+", 0, 1), (rf"CLCR \(Cockcroft-Gault\): {N} ml/min", 0, 1)]),
    ("exame físico", "Exame físico:", [(rf"- {rotulo}: .+\.", 1, 1) for rotulo in ROTULOS_DO_EXAME]),
    ("eventos", "Evolução / Eventos 24 h:", [(r"[A-ZÀ-Ú].+\.", 1, VARIAS)]),
    ("impressão", "Impressão / Problemas ativos:", [(r"\d+\. [^:]+: .+\.|   => .+", 1, VARIAS)]),
    ("plano", "Plano terapêutico e Condutas:", [
        (r"\d+\. (?!Profilaxias)[^:]+:(?: .+)?|- .+[;.]|   => .+", 1, VARIAS),
        (rf"\d+\. {PROFILAXIAS}\.", 1, 1)]),
]


def fora_da_forma(texto):
    """O que o texto de um leito tem de diferente da gramática: [] quando cada linha casa com a sua, na ordem."""
    blocos = [b.split("\n") for b in texto.rstrip("\n").split("\n\n")]
    if len(blocos) != len(GRAMATICA):
        return [f"{len(blocos)} blocos no texto, {len(GRAMATICA)} na forma"]
    erros = []
    for (secao, titulo, padroes), linhas in zip(GRAMATICA, blocos):
        if titulo:
            if not re.fullmatch(titulo, linhas[0]):
                erros.append(f"{secao}: título \"{linhas[0]}\"")
            linhas = linhas[1:]
        i = 0
        for padrao, minimo, maximo in padroes:
            n = 0
            while i < len(linhas) and n < maximo and re.fullmatch(padrao, linhas[i]):
                i, n = i + 1, n + 1
            if n < minimo:
                erros.append(f"{secao}: falta a linha {padrao}; está \"{linhas[i] if i < len(linhas) else ''}\"")
                break
        else:
            erros += [f"{secao}: linha fora da forma ou da ordem: \"{l}\"" for l in linhas[i:]]
    return erros


# os títulos como ele escreve, sem acento e em minúsculas
TITULOS = (("dispositivos", r"dispositivos( invasivos)?"), ("uso", r"uso"),
           ("exames complementares", r"exames complementares"),
           ("sinais vitais e balanço", r"(sinais vitais\b|balanco (24 h|\d\d - \d\d h)).*"),
           ("laboratório", r"laboratorio( .*)?"), ("exame físico", r"exame fisico( geral)?"),
           ("eventos", r"evolucao / eventos.*"), ("impressão", r"impressao / problemas ativos"),
           ("plano", r"plano terapeutico e condutas"))


def secao(linha):
    base = "".join(c for c in unicodedata.normalize("NFD", " ".join(linha.lower().split()))
                   if unicodedata.category(c) != "Mn")
    return next((nome for nome, rx in TITULOS if re.fullmatch(rf"{rx}\s*:", base)), None)


def _limpa(linha):
    linha = " ".join(linha.split())
    return "   " + linha if linha.startswith("=>") else linha


def recusadas(secao, linhas):
    _, titulo, padroes = next(s for s in GRAMATICA if s[0] == secao)
    limpas = [_limpa(l) for l in linhas]
    fora = [] if not titulo or re.fullmatch(titulo, limpas[0]) else [(0, "título")]
    lugar, vezes = 0, 0  # a linha-padrão corrente e quantas linhas já casaram com ela
    for i, linha in enumerate(limpas[1:] if titulo else limpas, start=1 if titulo else 0):
        casam = [j for j, (padrao, _, _) in enumerate(padroes) if re.fullmatch(padrao, linha)]
        cabe = next((j for j in casam if j > lugar or j == lugar and vezes < padroes[j][2]), None)
        if cabe is None:
            fora.append((i, "ordem" if casam else "forma"))
            continue
        lugar, vezes = cabe, vezes + 1 if cabe == lugar else 1
    return fora


# "4. Renal", "5 Profilaxias". "10.000 => 11.000" e "24 h de febre" são texto
ITEM = re.compile(r"\d+(?P<ponto>\.)? (?:(?<=\. )|(?=[A-ZÀ-Ú]))")


def _solta(linha):
    """Na Impressão, a linha sem número nem "=>": a leitura do problema de cima, quebrada em mais de uma linha."""
    return bool(linha) and not ITEM.match(linha) and not linha.startswith("   =>")


def _motivos(secao, linha, seguinte):
    """Por que a linha de texto livre foge da forma, em palavras fixas. As marcas que faltam no começo ou no meio dela
    (inicial maiúscula, o ponto do número, o "- " da ação, o ";" das Profilaxias) são "erro de digitação"."""
    item = ITEM.match(linha)
    resto = linha[item.end():] if item else linha
    rotulo = solta = sem_sistema = digitacao = False
    sem_ponto = not linha.endswith(".")
    if secao == "exame físico":
        rotulo = not re.match(rf"- (?:{'|'.join(ROTULOS_DO_EXAME)}): ", linha)
    elif secao == "eventos":
        digitacao = linha[0].islower()
    elif secao == "impressão":
        solta = _solta(linha) or _solta(seguinte)
        sem_sistema = bool(item) and ":" not in resto
        digitacao = bool(item) and not item["ponto"]
        sem_ponto = sem_ponto and not _solta(seguinte)  # o ponto é do fim da leitura
    elif item:
        profilaxias = resto.startswith("Profilaxias")
        titulo = ":" not in resto and seguinte.startswith("- ")  # "4. Renal": faltam os dois-pontos do fim
        sem_sistema = ":" not in resto and not titulo and not profilaxias
        digitacao = not item["ponto"] or profilaxias and not re.match(PROFILAXIAS, resto)
        sem_ponto = titulo or profilaxias and sem_ponto
    else:
        digitacao = not linha.startswith("- ")
        sem_ponto = not linha.endswith((";", "."))
    achados = (("rótulo do exame físico", rotulo), ("leitura em linha solta sob o problema", solta),
               ("item sem sistema", sem_sistema), ("erro de digitação", digitacao), ("pontuação final", sem_ponto))
    return [motivo for motivo, tem in achados if tem] or ["outra forma"]


def listadas(secao, linhas):
    limpas = [_limpa(l) for l in linhas] + [""]
    do_titulo = "título do exame físico" if secao == "exame físico" else "título"
    return [(i, {"título": [do_titulo], "ordem": ["ordem"]}.get(motivo) or _motivos(secao, limpas[i], limpas[i + 1]))
            for i, motivo in recusadas(secao, linhas)]
