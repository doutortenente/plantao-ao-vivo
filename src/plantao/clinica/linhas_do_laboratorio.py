"""Linha do bloco Laboratório como a evolução imprime.

A gaso sai só com os 7 itens de NOMES_NO_GASOMETRO, nessa ordem, com a data e a hora da coleta no rótulo; o resto do
gasômetro (Na, K, Hb, glicose…) não entra em lugar nenhum. As outras linhas saem sem zero à direita (CR, K e MG guardam
uma casa).
"""

import re

NOMES_NO_GASOMETRO = {
    "pH": r"ph",
    "pCO2": r"pco2",
    "pO2": r"po2",
    "HCO3": r"hco3-?",
    "BE": r"be(?:-?ecf)?",
    "SatO2": r"sato2|so2%?|sat",
    "Lactato": r"lactato|lac",
}
COM_UMA_CASA = {"CR", "K", "MG"}

ROTULO_DA_GASO = re.compile(r"(Gaso(?:metria)?\b[^:(]*(?:\([^)]*\))?\s*:)\s*(.*)", re.I)
UM_DOS_SETE = r"(?<!\w)(?:" + "|".join(NOMES_NO_GASOMETRO.values()) + r")(?![^\W\d_])"
NUMERO = r"(?:[-–−+]\s*)?[<>≤≥]?\s*[\d?]+(?:[.,][\d?]+)?"  # o ilegível vai com "?": "7,3?", "?"
UNIDADE = r"(?:\s*(?:%|mm\s?hg|mmol\s?/\s?l\b|meq\s?/\s?l\b|mg\s?/\s?dl\b|kpa\b))?"
# "7,31", "34 mmHg", "— => 4,1 => 2,0 mmol/L", "7,31 (?)"; se ainda vem número depois ("7, 31"), não é este o valor
VALOR = rf"(?:(?:—\s*|{NUMERO}{UNIDADE}\s*)=>\s*)*{NUMERO}{UNIDADE}(?:\s*\([^)]*\))?(?!\s*[.,]?\s*[\d?])(?!\s*=>)"
# ";", "·", "|", "/", "," e, antes de nome, "-", "–", "." e "+"; não parte o decimal ("7,31") nem a unidade ("mmol/L")
SEPARADOR_DA_GASO = (
    r"\s+/\s+|\s*[;·|]|\s*,\s*(?=[^\W\d_])|\s*/\s*(?=[^\W\d_])(?!(?:d?l|ml|mm[3³]?|kg|h|min)\b)|"
    r"\s+[-–+]\s+(?=[^\W\d_])|\.\s+(?=[^\W\d_])"
)
# valor fora do padrão ("não medido", "**7,10**") fica como veio, até o separador ou o próximo dos 7
TEXTO_LIVRE = rf"(?![\s;·|/,.–+-])(?:(?!{SEPARADOR_DA_GASO}|\s*{UM_DOS_SETE}).)+"
ITEM_DA_GASO = re.compile(rf"(?P<nome>{UM_DOS_SETE})\s*[.:=]?\s*(?P<valor>{VALOR}|{TEXTO_LIVRE})", re.I)
RESTO_DO_GASOMETRO = re.compile(
    r"(?<![^\W\d_])(na|k|t?hb|hct|ht|gli|glicose|glicemia|s[óo]dio|pot[áa]ssio|hemoglobina|hemat[óo]crito)"
    r"(?![^\W\d_])(?:\s+total)?\s*\+?\s*[-–.:=]?\s*[<>≤≥]?\s*[\d?]",  # com número: "na coleta" não é sódio
    re.I,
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


def itens_da_gaso(linha: str) -> dict[str, str]:
    """Os itens da linha Gaso que são dos 7, na ordem de NOMES_NO_GASOMETRO; item repetido vale o primeiro."""
    partes = ROTULO_DA_GASO.match(linha)
    achados: dict[str, str] = {}
    for item in ITEM_DA_GASO.finditer(partes[2] if partes else ""):
        sigla = _sigla_da_gaso(item["nome"])
        valor = item["valor"].strip()
        if sigla != "BE":  # só o BE tem sinal; nos outros o "-" separa o nome do valor
            valor = re.sub(r"^[-–−+]\s*", "", valor)
        achados.setdefault(sigla, valor)
    return {sigla: achados[sigla] for sigla in NOMES_NO_GASOMETRO if sigla in achados}


def resto_do_gasometro(linha: str) -> list[str]:
    """Na, K, Hb, Hct e glicose com valor na linha, como estão escritos."""
    partes = ROTULO_DA_GASO.match(linha)
    return list(dict.fromkeys(RESTO_DO_GASOMETRO.findall(partes[2] if partes else linha)))


def _limpar_gaso(linha: str) -> str:
    partes = ROTULO_DA_GASO.match(linha)
    itens = itens_da_gaso(linha)
    if not partes or not itens:
        return linha
    return f"{partes[1]} " + " / ".join(f"{sigla} {valor}" for sigla, valor in itens.items())


def _sigla_da_gaso(nome: str) -> str:
    return next(sigla for sigla, padrao in NOMES_NO_GASOMETRO.items() if re.fullmatch(padrao, nome, re.I))


def _tirar_zeros_do_exame(exame: str) -> str:
    partes = EXAME_ROTULADO.fullmatch(exame)
    if not partes:
        return exame
    casa_fixa = ",0" if partes[1].upper() in COM_UMA_CASA else ""

    def encurtar(numero: re.Match[str]) -> str:
        decimais = numero[2].rstrip("0")
        return numero[1] + (f",{decimais}" if decimais else casa_fixa)

    return partes[1] + partes[2] + re.sub(r"\b(\d+),(\d+)\b", encurtar, partes[3])
