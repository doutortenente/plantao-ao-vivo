"""Laboratório seriado de 72 h da ficha-cola, a partir do painel de exames (exames-laboratorio/).

Um ponto por dia de coleta, "a => b => c"; dia sem o exame é "—". No mesmo dia vale a última coleta, e a gasometria
não vence o laboratório central.
"""

import os
import re
from collections.abc import Iterable, Sequence
from datetime import date, datetime, time
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple
from zoneinfo import ZoneInfo

from PIL import ImageFont

from plantao.numeros_e_datas import escrever_numero, ler_numero

BRASILIA = ZoneInfo("America/Sao_Paulo")
DIAS_DA_JANELA = 3

# (sigla do leitor de laudos, rótulo na ficha)
ORDEM_DOS_EXAMES = (
    ("HB", "Hb"),
    ("PLAQ", "Plaq"),
    ("LEUCO", "Leuco"),
    ("UR", "Ur"),
    ("CR", "Cr"),
    ("NA", "Na"),
    ("K", "K"),
    ("MG", "Mg"),
    ("P", "P"),
    ("CA", "Ca"),
    ("CAI", "CaI"),
    ("ALB", "Alb"),
    ("pH", "pH"),
    ("pCO2", "pCO2"),
    ("HCO3", "HCO3"),
    ("Lactato", "Lac"),
    ("PCR", "PCR"),
    ("Troponina", "Trop"),
    ("INR", "INR"),
    ("TTPA", "TTPA"),
)
SIGLAS_DA_GASOMETRIA = {"pH", "pCO2", "pO2", "HCO3", "BE", "SatO2", "Lactato"}
AFINS_NA_MESMA_LINHA = {
    ("Hb", "Plaq"),
    ("Ur", "Cr"),
    ("Na", "K"),
    ("Mg", "P"),
    ("Mg", "CaI"),
    ("Ca", "CaI"),
    ("CaI", "Alb"),
    ("CaI", "Lac"),
    ("pH", "pCO2"),
    ("HCO3", "Lac"),
    ("PCR", "Trop"),
    ("Trop", "INR"),
    ("INR", "TTPA"),
}
# exame que perde os zeros à direita -> casas que ficam ("9,00" é "9,0"; "138,0" é "138")
CASAS_QUE_FICAM = {"HB": 1, "HT": 1, "UR": 1, "NA": 0, "pCO2": 0, "HCO3": 0, "TTPA": 0}

LARGURA_DA_COLUNA_CM = 7.9
CORPO_DA_FICHA_PT = 10
FONTE = "LiberationSerif-Regular.ttf"  # mesma métrica da Times New Roman
LARGURA_MEDIA_DO_CARACTERE_CM = 0.148  # Times em corpo 10, para quando a fonte não está instalada


class Coleta(NamedTuple):
    quando: datetime  # hora de Brasília
    grupo: str  # título do bloco no laudo
    valores: dict[str, str]


class Ponto(NamedTuple):
    quando: datetime
    valores: dict[str, str]


def ler_valores(painel: dict[str, Any]) -> tuple[dict[str, list[Coleta]], list[str]]:
    """Coletas de cada leito e avisos. Da gasometria só entram os sete itens da linha Gaso."""
    por_leito: dict[str, list[Coleta]] = {}
    avisos: list[str] = []
    for paciente in painel.get("pacientes") or []:
        leito = str(paciente.get("leito") or "").strip()
        if not leito:
            avisos.append(f"{paciente.get('nome') or '?'}: sem leito no pedido: ignorado")
            continue
        leito = leito.zfill(2)
        coletas: dict[tuple[datetime, str], dict[str, str]] = {}
        for valor in paciente.get("valores") or []:
            try:
                coletado_em, sigla, resultado, grupo = valor
                quando = datetime.fromisoformat(str(coletado_em)).astimezone(BRASILIA).replace(tzinfo=None)
            except (TypeError, ValueError):
                avisos.append(f"{leito}: valor fora do formato, ignorado: {valor!r}"[:200])
                continue
            grupo = str(grupo or "")
            if _e_gasometria(grupo) and sigla not in SIGLAS_DA_GASOMETRIA:
                continue
            coletas.setdefault((quando, grupo), {})[str(sigla)] = str(resultado)
        if coletas:
            em_ordem = [Coleta(quando, grupo, valores) for (quando, grupo), valores in sorted(coletas.items())]
            por_leito.setdefault(leito, []).extend(em_ordem)
    return por_leito, avisos


def _e_gasometria(grupo: str) -> bool:
    return "GASOMETRIA" in grupo.upper()


def series_do_painel(painel: dict[str, Any]) -> tuple[dict[str, dict[str, Any] | None], list[str]]:
    """Bloco `lab` da ficha por leito; a janela de todos termina na coleta mais recente do painel."""
    por_leito, avisos = ler_valores(painel)
    ultimo_dia = max((c.quando.date() for coletas in por_leito.values() for c in coletas), default=None)
    return {leito: bloco(coletas, ate=ultimo_dia) for leito, coletas in sorted(por_leito.items())}, avisos


def bloco(coletas: Sequence[Coleta], *, por_coleta: bool = False, ate: date | None = None) -> dict[str, Any] | None:
    """`lab_titulo` e `lab` da ficha do leito; sem coleta na janela, None."""
    coletas = sorted(coletas, key=lambda coleta: coleta.quando)
    pontos = _pontos_por_coleta(coletas, ate) if por_coleta else _pontos_por_dia(coletas, ate)
    if not pontos:
        return None
    itens = []
    for sigla, rotulo in ORDEM_DOS_EXAMES:
        if valores := serie([ponto.valores for ponto in pontos], sigla):
            itens.append(f"{rotulo} {valores}{' mil' if sigla == 'PLAQ' else ''}")
    linhas = parear(itens)
    if por_coleta:
        linhas.insert(0, "Coletas " + " · ".join(f"{ponto.quando:%d/%m %H h}" for ponto in pontos))
        titulo = f"LABORATÓRIO {pontos[0].quando:%d/%m %H h} => {pontos[-1].quando:%d/%m %H h}"
    else:
        titulo = "LABORATÓRIO " + " => ".join(f"{ponto.quando:%d/%m}" for ponto in pontos)
    if ate and pontos[-1].quando.date() < ate:
        titulo += f" ({ate:%d/%m} sem coleta)"
    return {"lab_titulo": titulo, "lab": linhas}


def _na_janela(coletas: Sequence[Coleta], ate: date | None) -> list[Coleta]:
    if not coletas:
        return []
    ate = ate or coletas[-1].quando.date()
    return [coleta for coleta in coletas if 0 <= (ate - coleta.quando.date()).days < DIAS_DA_JANELA]


def _pontos_por_coleta(coletas: Sequence[Coleta], ate: date | None) -> list[Ponto]:
    return [Ponto(coleta.quando, coleta.valores) for coleta in _na_janela(coletas, ate)]


def _pontos_por_dia(coletas: Sequence[Coleta], ate: date | None) -> list[Ponto]:
    por_dia: dict[date, dict[str, str]] = {}
    na_janela = _na_janela(coletas, ate)
    for coleta in na_janela:
        por_dia.setdefault(coleta.quando.date(), {})
    # a gasometria entra antes, para o laboratório central do mesmo dia ficar por cima
    for coleta in sorted(na_janela, key=lambda coleta: not _e_gasometria(coleta.grupo)):
        por_dia[coleta.quando.date()].update(coleta.valores)
    return [Ponto(datetime.combine(dia, time()), valores) for dia, valores in por_dia.items()]


def serie(pontos: Iterable[dict[str, str]], sigla: str) -> str | None:
    """Valores ligados por " => ", com "—" no ponto sem o exame; None quando nenhum ponto tem."""
    valores = [_valor_na_ficha(sigla, ponto[sigla]) if sigla in ponto else "—" for ponto in pontos]
    return " => ".join(valores) if any(valor != "—" for valor in valores) else None


def _valor_na_ficha(sigla: str, valor: str) -> str:
    valor = valor.strip()
    if sigla in CASAS_QUE_FICAM:
        return _sem_zeros_a_direita(valor, CASAS_QUE_FICAM[sigla])
    if sigla == "pH" and re.fullmatch(r"\d,\d{3,}", valor):
        return escrever_numero(ler_numero(valor), casas_minimas=2, meio_para_cima=False)
    if sigla == "PLAQ":
        algarismos = re.sub(r"\D", "", valor.split(",")[0])
        return str(round(int(algarismos) / 1000)) if len(algarismos) > 3 else valor
    return valor


def _sem_zeros_a_direita(valor: str, casas_que_ficam: int) -> str:
    inteiro, virgula, decimais = valor.partition(",")
    if not virgula:
        return valor
    decimais = decimais.rstrip("0").ljust(casas_que_ficam, "0")
    return f"{inteiro},{decimais}" if decimais else inteiro


def parear(itens: Sequence[str]) -> list[str]:
    """Junta dois exames afins e vizinhos numa linha quando cabem na coluna da ficha."""
    linhas: list[str] = []
    fila = list(itens)
    while fila:
        item = fila.pop(0)
        if fila and _dividem_a_linha(item, fila[0]):
            item = f"{item} | {fila.pop(0)}"
        linhas.append(item)
    return linhas


def _dividem_a_linha(item: str, seguinte: str) -> bool:
    afins = (item.split()[0], seguinte.split()[0]) in AFINS_NA_MESMA_LINHA
    return afins and largura_cm(f"{item}   |   {seguinte}") <= LARGURA_DA_COLUNA_CM


def largura_cm(texto: str) -> float:
    """Largura no corpo da ficha; a pasta das fontes muda pela variável PLANTAO_PASTA_DAS_FONTES."""
    fonte = _fonte_do_papel(os.environ.get("PLANTAO_PASTA_DAS_FONTES", "/usr/share/fonts"))
    if fonte is None:
        return len(texto) * LARGURA_MEDIA_DO_CARACTERE_CM
    return fonte.getlength(texto) / fonte.size * CORPO_DA_FICHA_PT * 2.54 / 72


@lru_cache
def _fonte_do_papel(pasta: str) -> ImageFont.FreeTypeFont | None:
    arquivo = next(Path(pasta).rglob(FONTE), None)
    return ImageFont.truetype(arquivo, 1000) if arquivo else None
