"""Texto da evolução: cabeçalho e as seções de cada leito, uma informação por linha.

- texto_do_plantao(plantao): (evolução de todos os leitos, avisos com os alertas primeiro). Aceita o plantão
  cru ou preparado; o texto já é o conteúdo do arquivo evolucoes.txt.
- texto_do_leito(leito, meta, calculado): o texto de um leito.
- secoes_do_leito(leito, calculado): [(título, linhas)]. A primeira é a de sinais vitais e balanço, com um item por
  linha; quem imprime passa essa por compactar.
- compactar(linhas): sem linha vazia e com o débito urinário na linha da diurese.
- exame_limpo(linha), conduta_limpa(linhas): espaços, " // " e ponto final; uma ordem por tópico.

`leito` é sempre o do plantão preparado, com os dias contados.
"""

import re

from plantao.clinica.avisos import Aviso, alertas_primeiro, aviso_do_leito
from plantao.clinica.balanco_hidrico import escrever_bh
from plantao.clinica.calcular_leito import LeitoCalculado, calcular_leito, preparar_plantao
from plantao.clinica.celulas_da_folha import escrever_medida
from plantao.clinica.linhas_do_laboratorio import limpar_linha
from plantao.clinica.sinais_vitais import UNIDADES, ResumoDoVital, suporte_em_linha_propria
from plantao.contrato_do_plantao import Leito, Meta, Plantao

Secao = tuple[str, list[str]]

ACHADO_COM_ROTULO = re.compile(r"(-\s*)?([^:]{1,40}):\s*(.*)")  # "- ACV: RCR em 2T"
ITEM_NUMERADO = re.compile(r"\d+\.\s")
ITEM_DE_PROFILAXIAS = re.compile(r"\d+\.\s*Profilaxia", re.I)
TEMA_E_ORDENS = re.compile(r"(\d+\.\s[^:]{1,40}:)\s*(.+)")  # "2. Renal: diurético; peso diário."


# ── plantão e leito ──────────────────────────────────────────────────────────


def texto_do_plantao(plantao: Plantao) -> tuple[str, list[Aviso]]:
    preparado, avisos_dos_dias = preparar_plantao(plantao)
    textos, avisos = [], []
    for leito in preparado.leitos:
        calculado = calcular_leito(leito, preparado.meta)
        textos.append(texto_do_leito(leito, preparado.meta, calculado))
        avisos += [aviso_do_leito(leito.leito, texto) for texto in calculado.avisos]
    return "\n\n".join(textos).rstrip() + "\n", alertas_primeiro(avisos + avisos_dos_dias)


def texto_do_leito(leito: Leito, meta: Meta, calculado: LeitoCalculado) -> str:
    (titulo, vitais_e_balanco), *outras = secoes_do_leito(leito, calculado)
    linhas = [_cabecalho(leito, meta)]
    for titulo_da_secao, conteudo in [(titulo, compactar(vitais_e_balanco)), *outras]:
        linhas += ["", titulo_da_secao, *conteudo]
    return "\n".join(linhas)


def _cabecalho(leito: Leito, meta: Meta) -> str:
    iniciais = f" ({leito.iniciais})" if leito.iniciais and leito.iniciais != leito.nome else ""
    dia = leito.dia_uti or (f"DH {leito.dia_internacao}" if leito.dia_internacao else "")
    data_e_turno = f"{meta.data} {leito.turno or meta.turno}".rstrip()
    return " — ".join(parte for parte in (f"LEITO {leito.leito}", leito.nome + iniciais, dia, data_e_turno) if parte)


# ── seções ───────────────────────────────────────────────────────────────────


def secoes_do_leito(leito: Leito, calculado: LeitoCalculado) -> list[Secao]:
    """Seção sem conteúdo não sai, menos a de eventos: fica o título para ele escrever."""
    secoes = [
        ("Laboratório:", _laboratorio(leito, calculado)),
        ("Exame físico:", [exame_limpo(linha) for linha in leito.exame_fisico]),
        ("Evolução / Eventos 24 h:", leito.evolucao),
        ("Impressão / Problemas ativos:", _numerar(leito.impressao)),
        ("Plano terapêutico e Condutas:", conduta_limpa(leito.conduta)),
    ]
    return [
        (_titulo_dos_vitais_e_balanco(leito, calculado), _vitais_e_balanco(leito, calculado)),
        *((titulo, linhas) for titulo, linhas in secoes if linhas or titulo.startswith("Evolução")),
    ]


def _titulo_dos_vitais_e_balanco(leito: Leito, calculado: LeitoCalculado) -> str:
    if calculado.tem_balanco and not leito.vitais:
        return f"Balanço {calculado.janela_balanco}:"
    if calculado.janela_balanco == calculado.janela:
        return f"Sinais vitais + balanço {calculado.janela}:"
    return f"Sinais vitais {calculado.janela} + balanço {calculado.janela_balanco}:"


def _laboratorio(leito: Leito, calculado: LeitoCalculado) -> list[str]:
    clcr = [] if calculado.clcr is None else [f"CLCR (Cockcroft-Gault): {calculado.clcr} ml/min"]
    return [limpar_linha(linha) for linha in leito.laboratorio] + clcr


def _numerar(linhas: list[str]) -> list[str]:
    return [linha if re.match(r"\d+\.", linha) else f"{i}. {linha}" for i, linha in enumerate(linhas, 1)]


# ── sinais vitais e balanço ──────────────────────────────────────────────────


def _vitais_e_balanco(leito: Leito, calculado: LeitoCalculado) -> list[str]:
    suporte_a_parte = suporte_em_linha_propria(leito.sup_o2)
    linhas = [_linha_do_vital(vital, None if suporte_a_parte else leito.sup_o2) for vital in calculado.vitais]
    if suporte_a_parte:
        linhas.append(f"Sup O2: {leito.sup_o2}")
    if calculado.peso:
        linhas.append(_linha_do_peso(calculado))
    if leito.dieta:
        linhas.append(f"Dieta: {leito.dieta}")
    for nome, valor in calculado.itens_do_balanco:
        linhas.append(f"{nome}: {valor}")
        if nome == "Diurese" and calculado.debito:
            linhas.append(calculado.debito.linha)
    linhas += [bomba.evolucao for bomba in calculado.infusoes]
    linhas += leito.outros_balanco
    if calculado.tem_balanco:
        linhas.append(f"BH: {escrever_bh(calculado.balanco.bh)}")
    return linhas


def _linha_do_vital(vital: ResumoDoVital, suporte: str | None) -> str:
    entre_parenteses = [f"({suporte})"] if vital.nome == "SpO2" and suporte else []
    return " ".join([f"{vital.nome}: {vital.valor} {UNIDADES[vital.nome]}", *entre_parenteses, *vital.flags])


def _linha_do_peso(calculado: LeitoCalculado) -> str:
    peso, altura = calculado.peso_altura
    partes = [f"Peso: {peso}"]
    if altura != "?":
        partes.append(f"Altura: {altura}")
    if calculado.pp and calculado.vc:
        minimo, maximo = calculado.vc
        predito = escrever_medida(round(calculado.pp))
        partes.append(f"Peso predito: {predito} kg (VC 6 - 8 ml/kg: {minimo} - {maximo} ml)")
    return " | ".join(partes)


def compactar(linhas: list[str]) -> list[str]:
    compactas: list[str] = []
    for linha in (linha.strip() for linha in linhas if linha.strip()):
        if linha.startswith("Débito urinário") and compactas and compactas[-1].startswith("Diurese"):
            compactas[-1] += f" | {linha}"
        else:
            compactas.append(linha)
    return compactas


# ── exame físico e plano ─────────────────────────────────────────────────────


def exame_limpo(linha: str) -> str:
    """O rótulo fica como o médico escreveu; a linha fecha com ponto."""
    linha = _sem_espaco_sobrando(linha)
    com_rotulo = ACHADO_COM_ROTULO.fullmatch(linha)
    marcador, rotulo, achados = com_rotulo.groups(default="") if com_rotulo else ("", "", linha)
    achados = re.sub(r"\s*//\s*", " // ", achados).strip()
    if achados and achados[-1] not in ".;:!":
        achados += "."
    return (marcador + (f"{rotulo.strip()}: " if com_rotulo else "") + achados).rstrip()


def conduta_limpa(linhas: list[str]) -> list[str]:
    """Item com uma ordem fica na linha do tema; com duas ou mais, cada uma vira um "- ". Profilaxias não se partem."""
    limpas = []
    em_profilaxias = False
    for linha in map(_sem_espaco_sobrando, linhas):
        if ITEM_NUMERADO.match(linha):
            em_profilaxias = bool(ITEM_DE_PROFILAXIAS.match(linha))
        limpas += [linha] if em_profilaxias else _uma_ordem_por_linha(linha)
    return limpas


def _uma_ordem_por_linha(linha: str) -> list[str]:
    if linha.startswith("- "):
        tema, ordens = [], _separar_ordens(linha[2:])
        fim = "." if linha.endswith(".") else ";"
    elif com_tema := TEMA_E_ORDENS.fullmatch(linha):
        tema, ordens = [com_tema[1]], _separar_ordens(com_tema[2])
        fim = "."
    else:
        return [linha]
    if len(ordens) < 2:
        return [linha]
    topicos = [ordem.rstrip(".;") for ordem in ordens]
    pontuacao = [";"] * (len(topicos) - 1) + [fim]
    return tema + [
        f"- {topico[:1].upper()}{topico[1:]}{ponto}" for topico, ponto in zip(topicos, pontuacao, strict=True)
    ]


def _separar_ordens(texto: str) -> list[str]:
    """Parte no ";" que está fora de parênteses: "Rocefin (D10; I: 25/11)" é uma ordem só."""
    ordens, atual, nivel = [], "", 0
    for letra in texto:
        nivel += (letra == "(") - (letra == ")")
        if letra == ";" and nivel == 0:
            ordens.append(atual)
            atual = ""
        else:
            atual += letra
    return [ordem.strip() for ordem in [*ordens, atual] if ordem.strip()]


def _sem_espaco_sobrando(texto: str) -> str:
    return " ".join(texto.split())
