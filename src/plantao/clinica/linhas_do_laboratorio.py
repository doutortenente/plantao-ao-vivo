"""Linha do bloco Laboratório como a evolução imprime.

A gaso sai só com os 7 itens de NOMES_NO_GASOMETRO, nessa ordem, com a data e a hora da coleta no rótulo; o resto do
gasômetro (Na, K, Hb, glicose…) não entra em lugar nenhum. As outras linhas saem sem zero à direita (CR, K e MG guardam
uma casa).
"""

import re

from plantao.texto_sem_acento import sem_acento

NOMES_NO_GASOMETRO = {
    "pH": r"ph",
    "pCO2": r"pco2",
    "pO2": r"po2",
    "HCO3": r"hco3-?",
    "BE": r"be(-?ecf)?",
    "SatO2": r"sato2|so2%?|sat",
    "Lactato": r"lactato|lac",
}
COM_UMA_CASA = {"CR", "K", "MG"}

ROTULO_DA_GASO = re.compile(r"(Gaso(?:metria)?\b[^:(]*(?:\([^)]*\))?\s*:)\s*(.*)", re.I)
# "; ", " · ", " | ", ", " e "/", com ou sem espaço; não parte o decimal ("7,31") nem a unidade ("mmol/L")
SEPARADOR_DA_GASO = re.compile(
    r"\s+/\s+|\s*[;·|]\s*|\s*,\s*(?=[^\W\d_])|\s*/\s*(?=[^\W\d_])(?!(?:d?l|ml|mm[3³]?|kg|h|min)\b)", re.I
)
LINHA_DE_EXAMES = re.compile(r"(HB|HT|PLAQ|LEUCO|UR|CR|NA|K|MG|CAI|P)\s*:", re.I)
EXAME_ROTULADO = re.compile(r"([A-Za-z0-9]+)(\s*:\s*)(.*)")


def limpar_linha(linha: str) -> str:
    linha = " ".join(linha.split())
    if linha.lower().startswith("gaso"):
        return _limpar_gaso(linha)
    if not LINHA_DE_EXAMES.match(linha):
        return linha
    return " | ".join(_tirar_zeros_do_exame(exame) for exame in linha.split(" | "))


def _limpar_gaso(linha: str) -> str:
    partes = ROTULO_DA_GASO.match(linha)
    if not partes:
        return linha
    achados: dict[str, str] = {}
    for item in SEPARADOR_DA_GASO.split(partes[2]):
        lido = re.match(r"([^\s:=]+)\s*[:=]?\s*(.+)", item.strip())
        sigla = _sigla_da_gaso(lido[1]) if lido else None
        if lido and sigla:
            achados.setdefault(sigla, lido[2].strip())
    if not achados:
        return linha
    return f"{partes[1]} " + " / ".join(f"{sigla} {achados[sigla]}" for sigla in NOMES_NO_GASOMETRO if sigla in achados)


def _sigla_da_gaso(nome: str) -> str | None:
    limpo = sem_acento(nome)
    return next((sigla for sigla, padrao in NOMES_NO_GASOMETRO.items() if re.fullmatch(padrao, limpo)), None)


def _tirar_zeros_do_exame(exame: str) -> str:
    partes = EXAME_ROTULADO.fullmatch(exame)
    if not partes:
        return exame
    casa_fixa = ",0" if partes[1].upper() in COM_UMA_CASA else ""

    def encurtar(numero: re.Match[str]) -> str:
        decimais = numero[2].rstrip("0")
        return numero[1] + (f",{decimais}" if decimais else casa_fixa)

    return partes[1] + partes[2] + re.sub(r"\b(\d+),(\d+)\b", encurtar, partes[3])
