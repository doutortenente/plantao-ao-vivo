"""Ajuste de cada leito a uma folha, medido no PDF.

Cede primeiro o espaço das anotações, depois a folga do exame físico e só então o tamanho da letra. A prescrição nunca
perde item: se o leito não cabe nem no mínimo, tenta menos ar entre as linhas, depois o SN na coluna 3, depois os dois.
"""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from plantao.clinica.calcular_leito import preparar_plantao
from plantao.contrato_do_plantao import Plantao
from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.formato_do_papel import CORPOS_DA_FICHA, FOLGA_DE_MEDICAO_CM
from plantao.documentos.paginas_do_pdf import contar_paginas
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha
from plantao.ficha_cola.word_da_ficha import gerar_word_da_ficha

Candidata = tuple[Plantao, AjusteDaFicha]  # plantão de um leito só

MINIMO = AjusteDaFicha(corpo=CORPOS_DA_FICHA[-1], linhas_de_anotacao=0, exame_compacto=True)
VARIANTES = (  # da mais arejada para a mais apertada
    MINIMO,
    replace(MINIMO, denso=True),
    replace(MINIMO, sn_na_coluna_3=True),
    replace(MINIMO, denso=True, sn_na_coluna_3=True),
)
LINHAS_DE_ANOTACAO = (14, 12, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0)

LIMITE_MINIMO_S = 180
LIMITE_POR_FICHA_S = 10


def ajustar_para_uma_folha(plantao: Plantao) -> tuple[dict[str, AjusteDaFicha], list[str]]:
    """(ajuste por número do leito, leitos que não couberam nem no mínimo).

    São três rodadas, cada uma com as candidatas de todos os leitos: a variante, o tamanho com o exame normal ou
    compacto, e as linhas de anotação. Tirar linha de anotação nunca aumenta a folha; por isso basta escolher o
    tamanho sem nenhuma linha e depois pôr de volta quantas couberem.
    """
    preparado, _ = preparar_plantao(plantao)
    leitos = [Plantao(meta=preparado.meta, leitos=[leito]) for leito in preparado.leitos]
    variantes = _primeiras_que_cabem([(leito, VARIANTES) for leito in leitos])
    cabem = [(leito, variante) for leito, variante in zip(leitos, variantes, strict=True) if variante]
    tamanhos = _primeiras_que_cabem([(leito, _tamanhos(variante)) for leito, variante in cabem])
    folhas = [(leito, tamanho or variante) for (leito, variante), tamanho in zip(cabem, tamanhos, strict=True)]
    com_linhas = _primeiras_que_cabem([(leito, _com_anotacoes(tamanho)) for leito, tamanho in folhas])

    ajustes = {leito.leito: VARIANTES[-1] for leito in preparado.leitos}
    for (leito, tamanho), ajuste in zip(folhas, com_linhas, strict=True):
        ajustes[leito.leitos[0].leito] = ajuste or tamanho
    nao_couberam = [
        leito.leito for leito, variante in zip(preparado.leitos, variantes, strict=True) if variante is None
    ]
    return ajustes, nao_couberam


def _tamanhos(variante: AjusteDaFicha) -> list[AjusteDaFicha]:
    return [
        replace(variante, corpo=corpo, exame_compacto=compacto)
        for corpo in CORPOS_DA_FICHA
        for compacto in (False, True)
    ]


def _com_anotacoes(ajuste: AjusteDaFicha) -> list[AjusteDaFicha]:
    return [replace(ajuste, linhas_de_anotacao=linhas) for linhas in LINHAS_DE_ANOTACAO]


def _primeiras_que_cabem(
    tentativas: Sequence[tuple[Plantao, Sequence[AjusteDaFicha]]],
) -> list[AjusteDaFicha | None]:
    """De cada leito, a primeira tentativa que dá uma folha, medindo as de todos os leitos juntas."""
    resultados = iter(_cabem([(leito, ajuste) for leito, ajustes in tentativas for ajuste in ajustes]))
    escolhidas = []
    for _, ajustes in tentativas:
        couberam = [ajuste for ajuste in ajustes if next(resultados)]
        escolhidas.append(couberam[0] if couberam else None)
    return escolhidas


def _cabem(candidatas: Sequence[Candidata]) -> list[bool]:
    """Mede com folga no pé: o Word desenha a folha mais alta que o LibreOffice."""
    with TemporaryDirectory(prefix="plantao-ficha-") as pasta:
        fichas = [
            gerar_word_da_ficha(
                leito, Path(pasta, f"{n}.docx"), {leito.leitos[0].leito: ajuste}, folga_no_pe_cm=FOLGA_DE_MEDICAO_CM
            )
            for n, (leito, ajuste) in enumerate(candidatas)
        ]
        limite_s = max(LIMITE_MINIMO_S, LIMITE_POR_FICHA_S * len(fichas))
        return [contar_paginas(pdf) == 1 for pdf in converter_para_pdf(fichas, Path(pasta, "pdf"), limite_s)]
