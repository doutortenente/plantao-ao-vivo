"""Word da evolução nos plantões reais: igual ao do gerador antigo e, no noturno de 19/12/2026, ao que foi entregue.

O diurno de 20/12/2026 não tem comparação com o entregue: o médico reescreveu a evolução no Word, em formato longo, e o
texto final não sai do plantao.json.
"""

import json
import re
from difflib import SequenceMatcher
from itertools import groupby
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from docx.oxml.ns import qn

from plantao.contrato_do_plantao import ler_plantao
from plantao.documentos.conferir_documentos import conferir_word
from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.paginas_do_pdf import contar_paginas
from plantao.evolucao.word_da_evolucao import gerar_word_da_evolucao, nome_do_arquivo

pytestmark = pytest.mark.real

NOTURNO = "19-12-26-uti2-not/noturno-19-12"
ENTREGUE_DO_NOTURNO = "19-12-26-uti2-not/outputs/19-12-26-uti2-evolucoes-noturno.docx"
MEDIDAS_DO_PARAGRAFO = (
    "space_before",
    "space_after",
    "line_spacing",
    "left_indent",
    "first_line_indent",
    "keep_with_next",
)
MEDIDAS_DA_FOLHA = (
    "page_width",
    "page_height",
    "orientation",
    "left_margin",
    "right_margin",
    "top_margin",
    "bottom_margin",
    "header_distance",
    "footer_distance",
)


def gerar_do_turno(turno: Path, pasta: Path) -> Path:
    plantao = ler_plantao(turno / "plantao.json")
    return gerar_word_da_evolucao(plantao, pasta / nome_do_arquivo(plantao.meta, "evolucoes", "docx"))


# ── formato efetivo: o do trecho ou parágrafo, senão o do estilo, senão o da base do estilo ──────────


def primeiro_definido(formatos: list[Any], atributo: str) -> Any:
    return next((valor for formato in formatos if (valor := getattr(formato, atributo)) is not None), None)


def estilo_e_bases(estilo: Any) -> list[Any]:
    return [] if estilo is None else [estilo, *estilo_e_bases(estilo.base_style)]


def letra(trecho: Any, paragrafo: Any) -> tuple[bool, str, float]:
    estilos = [*estilo_e_bases(trecho.style), *estilo_e_bases(paragrafo.style)]
    fontes = [trecho.font, *(estilo.font for estilo in estilos)]
    return (
        bool(primeiro_definido(fontes, "bold")),
        primeiro_definido(fontes, "name"),
        primeiro_definido(fontes, "size").pt,
    )


def trechos(paragrafo: Any) -> list[tuple[str, tuple[bool, str, float]]]:
    """Texto e letra, com os trechos vizinhos de mesma letra juntos."""
    com_letra = [(trecho.text, letra(trecho, paragrafo)) for trecho in paragrafo.runs if trecho.text]
    return [
        ("".join(texto for texto, _ in vizinhos), formato)
        for formato, vizinhos in groupby(com_letra, key=lambda trecho: trecho[1])
    ]


def fio(paragrafo: Any) -> dict[str, str] | None:
    elementos = [paragrafo._p, *(estilo.element for estilo in estilo_e_bases(paragrafo.style))]
    fios = [
        fio for elemento in elementos for fio in elemento.iterfind(f"{qn('w:pPr')}/{qn('w:pBdr')}/{qn('w:bottom')}")
    ]
    return dict(fios[0].attrib) if fios else None


def medidas(paragrafo: Any) -> dict[str, Any]:
    estilos = [estilo.paragraph_format for estilo in estilo_e_bases(paragrafo.style)]
    formatos = [paragrafo.paragraph_format, *estilos]
    return {medida: primeiro_definido(formatos, medida) for medida in MEDIDAS_DO_PARAGRAFO} | {"fio": fio(paragrafo)}


def folha(documento: Any) -> dict[str, Any]:
    (secao,) = documento.sections
    return {medida: getattr(secao, medida) for medida in MEDIDAS_DA_FOLHA}


# ── contra o gerador antigo: igualdade ───────────────────────────────────────


def test_word_igual_ao_do_gerador_antigo(turno_real: Path, tmp_path: Path):
    caminho = gerar_do_turno(turno_real, tmp_path)
    novo = Document(str(caminho))
    antigo = Document(str(turno_real / "referencia-gerador-antigo" / caminho.name))  # o nome do arquivo também é igual
    assert [p.text for p in novo.paragraphs] == [p.text for p in antigo.paragraphs]
    assert [trechos(p) for p in novo.paragraphs] == [trechos(p) for p in antigo.paragraphs]
    assert [medidas(p) for p in novo.paragraphs] == [medidas(p) for p in antigo.paragraphs]
    assert folha(novo) == folha(antigo)


def test_mesmo_numero_de_paginas_do_gerador_antigo(turno_real: Path, tmp_path: Path):
    novo = gerar_do_turno(turno_real, tmp_path)
    antigo = turno_real / "referencia-gerador-antigo" / novo.name
    (pdf_novo,) = converter_para_pdf([novo], tmp_path / "novo")
    (pdf_antigo,) = converter_para_pdf([antigo], tmp_path / "antigo")
    assert contar_paginas(pdf_novo) == contar_paginas(pdf_antigo)


def test_word_do_turno_passa_na_conferencia(turno_real: Path, tmp_path: Path):
    assert conferir_word(gerar_do_turno(turno_real, tmp_path), evolucao=True) == []


# ── contra o entregue do noturno ─────────────────────────────────────────────


def paragrafos_por_leito(documento: Any) -> dict[str, list[Any]]:
    """Parágrafos não vazios de cada leito, com o título dele."""
    por_leito: dict[str, list[Any]] = {}
    for paragrafo in documento.paragraphs:
        if titulo := re.match(r"LEITO (\S+)", paragrafo.text):
            por_leito[titulo[1]] = []
        if paragrafo.text.strip():
            por_leito[list(por_leito)[-1]].append(paragrafo)
    return por_leito


def linha(paragrafo: Any) -> str:
    return " ".join(paragrafo.text.split())


def linha_com_negrito(paragrafo: Any) -> str:
    """A linha com o começo em negrito entre asteriscos: "**BH:** + 50 ml"."""
    texto, (negrito, _, _) = trechos(paragrafo)[0]
    comeco = " ".join(texto.split())
    return f"**{comeco}**{linha(paragrafo)[len(comeco) :]}" if negrito else linha(paragrafo)


def diferencas(geradas: list[str], entregues: list[str]) -> list[tuple[str, str]]:
    """("gerado" ou "entregue", linha) do que não casa, na ordem do documento."""
    blocos = SequenceMatcher(None, geradas, entregues, autojunk=False).get_opcodes()
    return [
        diferenca
        for tipo, i, j, m, n in blocos
        if tipo != "equal"
        for diferenca in [
            *(("gerado", texto) for texto in geradas[i:j]),
            *(("entregue", texto) for texto in entregues[m:n]),
        ]
    ]


@pytest.fixture
def noturno(pasta_dos_plantoes_reais: Path, tmp_path: Path) -> tuple[Any, Any]:
    """O Word novo e o entregue."""
    novo = gerar_do_turno(pasta_dos_plantoes_reais / NOTURNO, tmp_path)
    return Document(str(novo)), Document(str(pasta_dos_plantoes_reais / ENTREGUE_DO_NOTURNO))


@pytest.fixture
def explicadas(pasta_dos_plantoes_reais: Path) -> set[tuple[str, str, str]]:
    """(leito, "gerado" ou "entregue", linha) do que já tem a causa registrada, fora do código novo."""
    registro = json.loads((pasta_dos_plantoes_reais / NOTURNO / "diferencas-explicadas.json").read_text("utf-8"))
    return {(d["leito"], lado, d[lado]) for d in registro if d["causa"] for lado in ("gerado", "entregue")}


def test_linhas_diferentes_do_entregue_estao_todas_explicadas(noturno, explicadas):
    novo, entregue = (paragrafos_por_leito(documento) for documento in noturno)
    assert list(novo) == list(entregue)
    for leito in novo:
        achadas = diferencas([linha(p) for p in novo[leito]], [linha(p) for p in entregue[leito]])
        assert [d for d in achadas if (leito, *d) not in explicadas] == []


def test_mesma_folha_e_letra_do_entregue(noturno):
    novo, entregue = noturno
    assert folha(novo) == folha(entregue)
    for documento in noturno:
        letras = {formato[1:] for p in documento.paragraphs for _, formato in trechos(p)}
        assert letras == {("Times New Roman", 10.0)}


def test_mesmo_rotulo_em_negrito_no_comeco_das_linhas_iguais(noturno, explicadas):
    novo, entregue = (paragrafos_por_leito(documento) for documento in noturno)
    for leito in novo:
        iguais = {linha(p) for p in novo[leito]} & {linha(p) for p in entregue[leito]}
        do_novo, do_entregue = (
            [linha_com_negrito(p) for p in documento[leito] if linha(p) in iguais] for documento in (novo, entregue)
        )
        assert [d for d in diferencas(do_novo, do_entregue) if (leito, *d) not in explicadas] == []
