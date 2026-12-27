"""Tira do Word pronto a fonte, o tamanho e a cor de cada trecho e as cores de fundo e de fio, e grava os fatos no banco.

Não decide nada: quem reprova é o teste `erro_formato_dos_documentos`, do dbt, contra a seed `formato_permitido`.
"""
from collections import Counter
from collections.abc import Iterator, Mapping
from pathlib import Path

import dlt
from docx import Document
from docx.document import Document as Word
from docx.oxml.ns import qn
from docx.styles.style import CharacterStyle
from docx.text.font import Font
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from pipeline_do_plantao.carregar_leitura_no_banco import tabela_do_bruto

CORES_NO_XML = {
    "fundo": ".//w:shd/@w:fill | .//w:highlight/@w:val",
    "fio": ".//w:pBdr/*/@w:color | .//w:tcBorders/*/@w:color | .//w:tblBorders/*/@w:color | .//w:bdr/@w:color",
}


def carregar_formato(pipeline: dlt.Pipeline, chave_plantao: str, documento_do_arquivo: Mapping[Path, str]) -> None:
    """Troca os fatos do plantão em `bruto.formato_dos_documentos`; `documento_do_arquivo` diz qual é cada Word."""
    pipeline.run(tabela_do_bruto("formato_dos_documentos", [
        {"chave_plantao": chave_plantao, "documento": documento, "arquivo": arquivo.name, "elemento": elemento,
         "fonte": fonte, "tamanho_em_pontos": tamanho, "cor": cor, "quantidade": quantidade}
        for arquivo, documento in documento_do_arquivo.items()
        for (elemento, fonte, tamanho, cor), quantidade in Counter(_fatos(Document(arquivo))).items()]))


def _fatos(word: Word) -> Iterator[tuple]:
    yield "estilo_normal", *_formatacao([word.styles["Normal"].font])
    for elemento in word.element.body.iter(qn("w:p")):  # `iter` entra também nas tabelas dentro de tabela
        paragrafo = Paragraph(elemento, word)
        do_paragrafo = _com_os_herdados(paragrafo.style)
        for trecho in (Run(pedaco, paragrafo) for pedaco in elemento.iter(qn("w:r"))):
            yield "trecho", *_formatacao([trecho.font, *_com_os_herdados(trecho.style), *do_paragrafo])
    for elemento, caminho in CORES_NO_XML.items():
        for cor in (*word.element.xpath(caminho), *word.styles.element.xpath(caminho)):
            yield elemento, None, None, cor


def _com_os_herdados(estilo: CharacterStyle | None) -> list[Font]:
    return [] if estilo is None else [estilo.font, *_com_os_herdados(estilo.base_style)]


def _formatacao(fontes: list[Font]) -> tuple[str | None, float | None, str | None]:
    """O que vale para o trecho é o primeiro definido, do trecho para o estilo e os que ele herda."""
    return (next((fonte.name for fonte in fontes if fonte.name), None),
            next((fonte.size.pt for fonte in fontes if fonte.size), None),
            next((str(fonte.color.rgb) for fonte in fontes if fonte.color.rgb), None))
