"""Linhas do bloco Laboratório: o que sai do gasômetro, zeros à direita e a série anterior => atual.

- limpar_linha(linha): uma linha como a evolução imprime: a gaso só com os 7 itens, com a data e a hora da coleta no
  rótulo; o resto sem zero à direita (CR, K e MG guardam uma casa).
- montar_linhas(atuais, anteriores): recebe {sigla: valor} (a coleta da gaso em "GASO_COLETA"); devolve as linhas do
  bloco, com série no hemograma e em UR e CR, e eletrólito só com o valor atual.
- GASO: as siglas do gasômetro que entram, em ordem; o resto (Na, K, Hb, glicose…) não entra em lugar nenhum.
"""

import re
from collections.abc import Iterable, Mapping

from plantao.clinica.celulas_da_folha import sem_acento

NOMES_NO_GASOMETRO = {
    "pH": r"ph",
    "pCO2": r"pco2",
    "pO2": r"po2",
    "HCO3": r"hco3-?",
    "BE": r"be(-?ecf)?",
    "SatO2": r"sato2|so2%?|sat",
    "Lactato": r"lactato|lac",
}
GASO = tuple(NOMES_NO_GASOMETRO)
UNIDADES = {"HB": "g/dl", "HT": "%", "PLAQ": "/mm3", "LEUCO": "/mm3", "UR": "mg/dl", "CR": "mg/dl"}
ELETROLITOS = ("NA", "K", "MG", "CAI", "P")
OUTROS = ("PCR", "Troponina", "D-dímero", "INR")
COM_UMA_CASA = {"CR", "K", "MG"}

ROTULO_DA_GASO = re.compile(r"(Gaso(?:metria)?\b[^:(]*(?:\([^)]*\))?\s*:)\s*(.*)", re.I)
LINHA_DE_EXAMES = re.compile(r"(HB|HT|PLAQ|LEUCO|UR|CR|NA|K|MG|CAI|P)\s*:", re.I)
EXAME_ROTULADO = re.compile(r"([A-Za-z0-9]+)(\s*:\s*)(.*)")


# ── limpeza da linha ─────────────────────────────────────────────────────────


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
    for item in re.split(r"\s+[/|]\s+", partes[2]):
        lido = re.match(r"([^\s:=]+)\s*[:=]?\s*(.+)", item.strip())
        sigla = _sigla_da_gaso(lido[1]) if lido else None
        if lido and sigla:
            achados.setdefault(sigla, lido[2].strip())
    if not achados:
        return linha
    return f"{partes[1]} " + " / ".join(f"{sigla} {achados[sigla]}" for sigla in GASO if sigla in achados)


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


# ── série anterior => atual ──────────────────────────────────────────────────


def montar_linhas(atuais: Mapping[str, str], anteriores: Mapping[str, str] | None = None) -> list[str]:
    anteriores = anteriores or {}

    def em_serie(*siglas: str) -> list[str]:
        return [
            f"{sigla}: {anteriores[sigla] + ' => ' if anteriores.get(sigla) else ''}{atuais[sigla]} {UNIDADES[sigla]}"
            for sigla in siglas
            if sigla in atuais
        ]

    def so_o_atual(siglas: Iterable[str], separador: str = " ") -> list[str]:
        return [f"{sigla}{separador}{atuais[sigla]}" for sigla in siglas if sigla in atuais]

    diferencial = f" (seg {atuais['SEG']} % / bast {atuais['BAST']} %)" if {"SEG", "BAST"} <= atuais.keys() else ""
    gaso, outros = so_o_atual(GASO), so_o_atual(OUTROS)
    linhas = [
        " | ".join(em_serie("HB", "HT", "PLAQ")),
        *(leucocitos + diferencial for leucocitos in em_serie("LEUCO")),
        " | ".join(em_serie("UR", "CR") + so_o_atual(ELETROLITOS, ": ")),
        f"Gaso ({atuais.get('GASO_COLETA') or '?'}): " + " / ".join(gaso) if gaso else "",
        "Outros: " + " / ".join(outros) if outros else "",
    ]
    return [linha for linha in linhas if linha]
