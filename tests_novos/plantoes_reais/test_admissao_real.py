"""As duas admissões entregues em 19 e 20/12/2026, regeradas do próprio texto e comparadas com o Word entregue."""

from itertools import groupby
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from plantao.admissao.word_da_admissao import conferir_admissao, gerar_word_da_admissao
from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.paginas_do_pdf import contar_paginas

pytestmark = pytest.mark.real

PLANTAO = "19-12-26-uti2-not"
ENTREGUES = (
    f"{PLANTAO}/outputs/19-12-26-uti2-admissao-leito03.docx",
    f"{PLANTAO}/20-12-26-uti2-diurno/outputs/20-12-26-uti2-admissao-leito09.docx",
)


@pytest.fixture(params=ENTREGUES, ids=["leito03", "leito09"])
def entregue(request: pytest.FixtureRequest, pasta_dos_plantoes_reais: Path) -> Path:
    return pasta_dos_plantoes_reais / request.param


@pytest.fixture
def gerado(entregue: Path, tmp_path: Path) -> Path:
    nota = "\n".join(paragrafo.text for paragrafo in Document(str(entregue)).paragraphs)
    return gerar_word_da_admissao(nota, tmp_path)


def test_mesmo_nome_de_arquivo(gerado: Path, entregue: Path):
    assert gerado.name == entregue.name


def test_mesmos_paragrafos_negrito_fonte_e_tamanho(gerado: Path, entregue: Path):
    assert _letras_por_paragrafo(gerado) == _letras_por_paragrafo(entregue)


def test_mesma_folha_e_mesmo_espacamento(gerado: Path, entregue: Path):
    assert _folha(gerado) == _folha(entregue)


def test_mesmo_numero_de_paginas_e_passa_na_conferencia(gerado: Path, entregue: Path, tmp_path: Path):
    assert conferir_admissao(gerado) == []
    (pdf_entregue,) = converter_para_pdf([entregue], tmp_path / "entregue")
    assert contar_paginas(gerado.with_suffix(".pdf")) == contar_paginas(pdf_entregue)


def _letras_por_paragrafo(docx: Path) -> list[list[tuple[Any, str]]]:
    """Por parágrafo, os trechos seguidos de mesma letra: ((negrito, fonte, tamanho), texto)."""
    return [_trechos(paragrafo) for paragrafo in Document(str(docx)).paragraphs]


def _trechos(paragrafo: Paragraph) -> list[tuple[Any, str]]:
    com_texto = [trecho for trecho in paragrafo.runs if trecho.text]
    grupos = groupby(com_texto, key=lambda trecho: _letra(trecho, paragrafo))
    return [(letra, "".join(trecho.text for trecho in grupo)) for letra, grupo in grupos]


def _letra(trecho: Run, paragrafo: Paragraph) -> tuple[bool, str | None, float | None]:
    fontes = [trecho.font, trecho.style.font]
    estilo: Any = paragrafo.style
    while estilo is not None:
        fontes.append(estilo.font)
        estilo = estilo.base_style
    tamanho = _primeiro(fonte.size for fonte in fontes)
    return bool(_primeiro(fonte.bold for fonte in fontes)), _primeiro(f.name for f in fontes), tamanho and tamanho.pt


def _primeiro(valores: Any) -> Any:
    return next((valor for valor in valores if valor is not None), None)


def _folha(docx: Path) -> tuple[Any, ...]:
    documento = Document(str(docx))
    secao = documento.sections[0]
    paragrafo = documento.styles["Normal"].paragraph_format
    return (
        (secao.page_width, secao.page_height),
        (secao.left_margin, secao.right_margin, secao.top_margin, secao.bottom_margin),
        (paragrafo.space_before, paragrafo.space_after, paragrafo.line_spacing),
    )
