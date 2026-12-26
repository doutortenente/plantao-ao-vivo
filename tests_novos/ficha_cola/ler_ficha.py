"""Lê o Word da ficha-cola nos testes: parágrafos na ordem do papel, células e o fundo cinza de cada um."""

import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as Documento
from docx.oxml.ns import qn
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

from plantao.contrato_do_plantao import Leito, Meta, Plantao
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha
from plantao.ficha_cola.word_da_ficha import gerar_word_da_ficha


def ficha_do_leito(leito: Leito, meta: Meta, ajuste: AjusteDaFicha | None = None) -> Documento:
    with tempfile.TemporaryDirectory() as pasta:
        ajustes = {leito.leito: ajuste} if ajuste else None
        return Document(str(gerar_word_da_ficha(Plantao(meta=meta, leitos=[leito]), Path(pasta, "f.docx"), ajustes)))


def paragrafos(onde: Documento | _Cell) -> Iterator[Paragraph]:
    for bloco in onde.iter_inner_content():
        if isinstance(bloco, Paragraph):
            yield bloco
            continue
        for celula in celulas(bloco):
            yield from paragrafos(celula)


def celulas(tabela: Table) -> Iterator[_Cell]:
    """Cada célula uma vez, mesmo a mesclada."""
    for linha in tabela.rows:
        yield from dict((id(celula._tc), celula) for celula in linha.cells).values()


def linhas(onde: Documento | _Cell) -> list[str]:
    """Textos não vazios, um por parágrafo."""
    return [paragrafo.text for paragrafo in paragrafos(onde) if paragrafo.text.strip()]


def colunas(documento: Documento) -> list[list[str]]:
    """Linhas das três colunas do corpo: controles, prescrição e pendências."""
    return [linhas(celula) for celula in celulas(documento.tables[1])]


def achar(documento: Documento, comeco: str) -> Paragraph:
    return next(paragrafo for paragrafo in paragrafos(documento) if paragrafo.text.startswith(comeco))


def _valor_no_estilo(paragrafo: Paragraph, marca: str) -> Any:
    estilo: Any = paragrafo.style
    while estilo is not None:
        achado = estilo.element.find(f"{qn('w:pPr')}/{qn(marca)}")
        if achado is not None:
            return achado
        estilo = estilo.base_style
    return None


def fundo(paragrafo: Paragraph) -> str | None:
    sombra = _valor_no_estilo(paragrafo, "w:shd")
    return None if sombra is None else sombra.get(qn("w:fill"))


def lados_com_borda(paragrafo: Paragraph) -> set[str]:
    bordas = _valor_no_estilo(paragrafo, "w:pBdr")
    return set() if bordas is None else {lado.tag.rsplit("}", 1)[-1] for lado in bordas}


def fundo_da_celula(celula: _Cell) -> str | None:
    sombra = celula._tc.find(f"{qn('w:tcPr')}/{qn('w:shd')}")
    return None if sombra is None else sombra.get(qn("w:fill"))


def celulas_de_dentro(onde: Documento | _Cell) -> Iterator[_Cell]:
    """Todas as células, entrando nas grades de dentro das colunas."""
    for tabela in onde.tables:
        for celula in celulas(tabela):
            yield celula
            yield from celulas_de_dentro(celula)
