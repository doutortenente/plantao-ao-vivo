"""Word da evolução: um leito por página, com os estilos de modelos/modelo-evolucao.docx.

Letra, margens, espaços, recuos, fios e quebra de página moram nos estilos do modelo. Aqui só se escolhe o estilo de
cada parágrafo e os trechos que saem em negrito. O conteúdo e a ordem vêm de texto_da_evolucao.
"""

import re
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path

from docx import Document
from docx.document import Document as Documento

from plantao.clinica.calcular_leito import calcular_leito, preparar_plantao
from plantao.contrato_do_plantao import Leito, Meta, Plantao
from plantao.evolucao.texto_da_evolucao import Secao, compactar, secoes_do_leito

MODELO_DA_EVOLUCAO = Path(__file__).resolve().parent.parent / "modelos" / "modelo-evolucao.docx"


class EstiloDoParagrafo(StrEnum):
    TITULO_DO_LEITO = "Leito título"
    SUBTITULO_DO_LEITO = "Leito subtítulo"
    SECAO = "Seção"
    SECAO_VAZIA = "Seção vazia"  # separa o fio de dois títulos seguidos: sem ele o Word junta os dois
    LINHA = "Linha"
    LINHA_COM_MARCADOR = "Linha com marcador"
    LINHA_DO_PLANO = "Linha do plano"


class EstiloDoTrecho(StrEnum):
    ROTULO = "Rótulo"
    FLAG = "Flag"


Trecho = tuple[str, EstiloDoTrecho | None]

FLAG = re.compile(r"(\[[^\]]*x [<>][^\]]*\]|\[KDIGO [^\]]*\])")  # "[2x < 65]" e "[KDIGO 2 pelo débito]"
ROTULO_E_VALOR = re.compile(r"((?:-\s)?(?:[^:(]|\([^)]*\)){1,40}:)(.*)")  # a hora vai no rótulo: "Gaso (05/12 00:34):"
NUMERO_E_PROBLEMA = re.compile(r"(\d+\.\s)(.*)")
TEMA_E_ORDEM = re.compile(r"(\d+\.\s[^:]{1,40}:)(.*)")
MARCADOR = re.compile(r"\d+\.\s|-\s")
EVOLUCAO_DO_TURNO = {"noturno": "noturna", "diurno": "diurna"}


def nome_do_arquivo(meta: Meta, classe: str, extensao: str) -> str:
    """DD-MM-AA-utiN-<classe>-<turno>.<extensao>, ex.: 11-10-26-uti2-ficha-cola-diurno.docx"""
    dia, mes, ano = meta.data.strip().split("/")
    unidade = "".join(meta.unidade.split()).lower()
    turno = "-".join(meta.turno.lower().split())
    partes = [dia, mes, ano[-2:], unidade, classe, turno]
    return "-".join(parte for parte in partes if parte) + f".{extensao}"


def gerar_word_da_evolucao(plantao: Plantao, caminho: Path) -> Path:
    """Aceita o plantão cru ou preparado."""
    preparado, _ = preparar_plantao(plantao)
    documento = Document(str(MODELO_DA_EVOLUCAO))
    for leito in preparado.leitos:
        _escrever_leito(documento, leito, preparado.meta)
    documento.save(str(caminho))
    return caminho


def _escrever_leito(documento: Documento, leito: Leito, meta: Meta) -> None:
    documento.add_paragraph(f"LEITO {leito.leito}  {leito.nome}", EstiloDoParagrafo.TITULO_DO_LEITO)
    documento.add_paragraph(_subtitulo(leito, meta), EstiloDoParagrafo.SUBTITULO_DO_LEITO)
    (titulo, vitais_e_balanco), *outras = secoes_do_leito(leito, calcular_leito(leito, meta))
    for secao in [(titulo, compactar(vitais_e_balanco)), *outras]:
        _escrever_secao(documento, secao)


def _subtitulo(leito: Leito, meta: Meta) -> str:
    evolucao = f"Evolução {EVOLUCAO_DO_TURNO.get(meta.turno, meta.turno)} {meta.unidade}".strip()
    return "  ·  ".join(parte for parte in (leito.idade_sexo, leito.dia_uti, evolucao, meta.data) if parte)


def _escrever_secao(documento: Documento, secao: Secao) -> None:
    titulo, linhas = secao
    documento.add_paragraph(titulo, EstiloDoParagrafo.SECAO)
    escritas = [linha for linha in linhas if linha.strip()]
    if not escritas:
        documento.add_paragraph(style=EstiloDoParagrafo.SECAO_VAZIA)
    for linha in escritas:
        paragrafo = documento.add_paragraph(style=_estilo_da_linha(titulo, linha))
        for texto, estilo in _trechos_da_linha(titulo, linha):
            if texto:
                paragrafo.add_run(texto, estilo)


def _estilo_da_linha(titulo: str, linha: str) -> EstiloDoParagrafo:
    if titulo.startswith("Plano") and linha.startswith("- "):
        return EstiloDoParagrafo.LINHA_DO_PLANO
    return EstiloDoParagrafo.LINHA_COM_MARCADOR if MARCADOR.match(linha) else EstiloDoParagrafo.LINHA


# ── o que sai em negrito ─────────────────────────────────────────────────────


def _trechos_da_linha(titulo: str, linha: str) -> Iterator[Trecho]:
    if titulo.startswith("Evolução"):
        yield from _com_flags(linha)
    elif titulo.startswith("Impressão"):
        yield from _com_comeco_em_negrito(NUMERO_E_PROBLEMA, linha)
    elif titulo.startswith("Plano"):
        yield from _com_comeco_em_negrito(TEMA_E_ORDEM, linha)
    elif titulo.startswith(("Sinais vitais", "Balanço")):
        yield from _com_varios_rotulos(linha)
    else:
        yield from _com_rotulo(linha)


def _com_comeco_em_negrito(padrao: re.Pattern[str], linha: str) -> Iterator[Trecho]:
    if partes := padrao.fullmatch(linha):
        yield partes[1], EstiloDoTrecho.ROTULO
        yield partes[2], None
    else:
        yield linha, None


def _com_varios_rotulos(linha: str) -> Iterator[Trecho]:
    """Cada item com o seu rótulo: "Diurese: 700 ml | Débito urinário: 0,49 ml/kg/h"."""
    for i, item in enumerate(linha.split(" | ")):
        if i:
            yield " | ", None
        yield from _com_rotulo(item)


def _com_rotulo(linha: str) -> Iterator[Trecho]:
    if partes := ROTULO_E_VALOR.fullmatch(linha):
        yield partes[1], EstiloDoTrecho.ROTULO
        linha = partes[2]
    yield from _com_flags(linha)


def _com_flags(texto: str) -> Iterator[Trecho]:
    for parte in FLAG.split(texto):
        yield parte, EstiloDoTrecho.FLAG if FLAG.fullmatch(parte) else None
