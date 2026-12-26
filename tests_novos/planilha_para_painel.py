"""Relê uma planilha de exames entregue no formato do painel de exames-laboratorio/, para gerar de novo e comparar."""

import re
from collections import Counter
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.cell import Cell
from openpyxl.worksheet.worksheet import Worksheet

LINHA_DO_CABECALHO = 4
PRIMEIRA_COLETA = 3  # coluna C
CULTURAS = "CULTURAS"
PENDENTES = "PENDENTES NO SITE"
JA_HA_RESULTADO = " (já há resultado desta coleta na tabela)"
URINA = "URINA TIPO I"

# rótulo na planilha -> (sigla, nome no painel), como o leitor de laudos os escreve
NO_LAUDO = {
    "Hb": ("HB", "Hemoglobina (HEMOGRAMA)"),
    "Ht": ("HT", "Hematócrito (HEMOGRAMA)"),
    "Leucócitos": ("LEUCO", "Leucócitos (HEMOGRAMA)"),
    "Bastões %": ("BAST", "Bastonetes (HEMOGRAMA)"),
    "Bastões /mm³": ("", "Bastonetes (abs) (HEMOGRAMA)"),
    "Segmentados %": ("SEG", "Segmentados (HEMOGRAMA)"),
    "Segmentados /mm³": ("", "Segmentados (abs) (HEMOGRAMA)"),
    "Plaquetas": ("PLAQ", "Plaquetas (HEMOGRAMA)"),
    "pH": ("pH", "pH (GASOMETRIA STAT)"),
    "pCO2": ("pCO2", "pCO2 (GASOMETRIA STAT)"),
    "pO2": ("pO2", "pO2 (GASOMETRIA STAT)"),
    "HCO3": ("HCO3", "HCO3 (GASOMETRIA STAT)"),
    "BE": ("BE", "BE-ecf (GASOMETRIA STAT)"),
    "SO2": ("SatO2", "SO2% (GASOMETRIA STAT)"),
    "Lactato": ("Lactato", "Lac (GASOMETRIA STAT)"),
    "Ureia": ("UR", "UREIA"),
    "Creatinina": ("CR", "CREATININA"),
    "Na": ("NA", "SODIO"),
    "K": ("K", "POTASSIO"),
    "Mg": ("MG", "MAGNESIO"),
    "Ca iônico": ("CAI", "CÁLCIO IÔNICO"),
    "Ca total": ("", "CÁLCIO"),
    "Fósforo": ("P", "FOSFORO"),
    "INR": ("INR", "INR (TEMPO DE ATIVIDADE DA PROTROMBINA)"),
    "TP": ("", "Tempo de Protrombina (TEMPO DE ATIVIDADE DA PROTROMBINA)"),
    "TTPA": ("TTPA", "TTPA (TEMPO DE TROMBOPLASTINA PARCIAL)"),
    "Ativ. protromb.": ("", "Atividade de Protrombina (TEMPO DE ATIVIDADE DA PROTROMBINA)"),
    "PCR": ("PCR", "PROTEÍNA C REATIVA"),
    "Troponina": ("Troponina", "Troponina (PAINEL CARDÍACO)"),
    "D-dímero": ("D-dímero", "D-DIMERO"),
}
# a planilha calcula estas linhas; o painel não as traz
CALCULADAS = {"Tipo", "Neutrófilos"}


def planilha_para_painel(caminho_xlsx: Path) -> dict[str, Any]:
    livro = load_workbook(caminho_xlsx)
    resumo = livro.worksheets[0]
    consulta = re.search(r"consulta de (\S+ \S+) \(UTC\)", _texto(resumo["A2"]))
    assert consulta
    gerado_em = datetime.strptime(consulta[1], "%d/%m/%Y %H:%M").isoformat() + ".000Z"
    return {
        "plantao": _texto(resumo["A1"]).removeprefix("EXAMES DA INTERNAÇÃO · "),
        "gerado_em": gerado_em,
        "referencia": gerado_em,
        "pacientes": [_paciente(aba) for aba in livro.worksheets[1:]],
    }


def _paciente(aba: Worksheet) -> dict[str, Any]:
    leito, nome = _texto(aba["A1"]).removeprefix("LEITO ").split("  ·  ")
    desde = re.search(r"busca desde (\S+)", _texto(aba["A2"]))
    assert desde
    return {
        "leito": leito,
        "nome": nome,
        "nome_curto": aba.title.split(" ", 1)[1],
        "desde": datetime.strptime(desde[1], "%d/%m/%Y").date().isoformat(),
        "exames": list(_exames(aba)),
        "culturas": list(_culturas(aba)),
        "pendentes": list(_pendentes(aba)),
    }


def _exames(aba: Worksheet) -> Iterator[dict[str, str]]:
    coletas = [str(c.value).replace("\n", " ") for c in aba[LINHA_DO_CABECALHO][PRIMEIRA_COLETA - 1 :] if c.value]
    vistas: Counter[str] = Counter()
    ordem_na_coleta = []  # 2 colunas com a mesma data e hora: 2 gasometrias da mesma coleta
    for coleta in coletas:
        ordem_na_coleta.append(vistas[coleta])
        vistas[coleta] += 1
    grupo = ""
    for linha in aba.iter_rows(min_row=LINHA_DO_CABECALHO + 1):
        rotulo, unidade = linha[0].value, linha[1].value or ""
        if rotulo == CULTURAS:
            return
        if rotulo is None or rotulo in CALCULADAS:
            continue
        if linha[0].font.sz == 10:  # faixa do grupo
            grupo = rotulo
            continue
        sigla, nome = _nome_no_laudo(rotulo, unidade, grupo)
        for ordem in range(max(ordem_na_coleta) + 1):
            serie = [
                f"{valor} ({coleta})"
                for celula, coleta, desta in zip(linha[PRIMEIRA_COLETA - 1 :], coletas, ordem_na_coleta, strict=False)
                if desta == ordem and celula.value is not None
                for valor in _valores_no_laudo(rotulo, celula.value)
            ]
            if serie:
                yield {"nome": nome, "sigla": sigla, "unidade": unidade, "serie": " | ".join(serie)}


def _nome_no_laudo(rotulo: str, unidade: str, grupo: str) -> tuple[str, str]:
    if grupo == URINA:
        return "", f"{rotulo} (URINA TIPO I)"
    return NO_LAUDO.get(rotulo) or NO_LAUDO.get(f"{rotulo} {unidade}") or ("", rotulo.upper())


def _valores_no_laudo(rotulo: str, valor: str | int | float) -> list[str]:
    if isinstance(valor, str):
        return valor.split(" / ")  # tira química e sedimento da urina na mesma célula
    if rotulo == "Densidade":
        return [f"{valor:.3f}"]
    if isinstance(valor, int):
        return [f"{valor:,}".replace(",", ".")]
    return [str(valor).replace(".", ",")]


def _culturas(aba: Worksheet) -> Iterator[dict[str, str]]:
    for linha in _linhas_da_secao(aba, CULTURAS):
        coleta, liberado, exame, resultado = (_texto(linha[i]) for i in (0, 1, 2, 5))
        if coleta in ("Coleta", "sem registro"):
            continue
        organismo, separador, sensibilidade = resultado.partition(" | ")
        if exame == "ANTIBIOGRAMA" and separador and not re.match(r"[SIR]: ", organismo):
            exame, resultado = f"{exame} - {organismo}", sensibilidade
        yield {"coleta": coleta, "liberado": liberado, "exame": exame, "resultado": resultado}


def _pendentes(aba: Worksheet) -> Iterator[dict[str, Any]]:
    for linha in _linhas_da_secao(aba, PENDENTES):
        texto = _texto(linha[0]).removesuffix(JA_HA_RESULTADO)
        if texto == "nenhum":
            continue
        coleta, exames = texto[:11], texto[13:].split(", ")
        yield {"coleta": coleta, "exames": [nome for exame in exames for nome in _repetidos(exame)]}


def _repetidos(exame: str) -> list[str]:
    vezes = re.fullmatch(r"(.+) \(x(\d+)\)", exame)
    return [vezes[1]] * int(vezes[2]) if vezes else [exame]


def _linhas_da_secao(aba: Worksheet, titulo: str) -> Iterator[tuple[Cell, ...]]:
    linhas = aba.iter_rows()
    for linha in linhas:
        if linha[0].value == titulo:
            break
    for linha in linhas:
        if linha[0].value is None:
            return
        yield linha


def _texto(celula: Any) -> str:
    return "" if celula.value is None else str(celula.value)
