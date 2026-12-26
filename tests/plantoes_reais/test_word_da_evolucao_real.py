"""Word da evolução nos plantões reais: igual ao do gerador antigo e, no noturno de 19/12/2026, ao que foi entregue.

O diurno de 20/12/2026 não tem comparação com o entregue: o médico reescreveu a evolução no Word, em formato longo, e o
texto final não sai do plantao.json.
"""

import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from plantoes_reais.diferencas_explicadas import LADOS, linhas_diferentes, sem_explicacao
from plantoes_reais.formato_do_word import folha, formatos_diferentes, medidas, trechos
from plantoes_reais.plantao_do_turno import plantao_do_turno

from plantao.documentos.conferir_documentos import conferir_word
from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.nome_do_arquivo import nome_do_arquivo
from plantao.documentos.paginas_do_pdf import contar_paginas
from plantao.evolucao.word_da_evolucao import gerar_word_da_evolucao

pytestmark = pytest.mark.real

NOTURNO = "19-12-26-uti2-not/noturno-19-12"
ENTREGUE_DO_NOTURNO = "19-12-26-uti2-not/outputs/19-12-26-uti2-evolucoes-noturno.docx"
REGISTRO = f"{NOTURNO}/diferencas-explicadas.json"
DOCUMENTO = "evolução do noturno-19-12"
TODOS = "todos"  # no lugar do leito, a diferença que é do documento inteiro


def gerar_do_turno(turno: Path, pasta: Path) -> Path:
    plantao = plantao_do_turno(turno)
    return gerar_word_da_evolucao(plantao, pasta / nome_do_arquivo(plantao.meta, "evolucoes", "docx"))


# ── contra o gerador antigo: igualdade ───────────────────────────────────────


def test_word_igual_ao_do_gerador_antigo(turno_real: Path, tmp_path: Path):
    caminho = gerar_do_turno(turno_real, tmp_path)
    novo = Document(str(caminho))
    antigo = Document(str(turno_real / "referencia-gerador-antigo" / caminho.name))  # o nome do arquivo também é igual
    assert [p.text for p in novo.paragraphs] == [p.text for p in antigo.paragraphs]
    assert [trechos(p) for p in novo.paragraphs] == [trechos(p) for p in antigo.paragraphs]
    medidas_do_novo, medidas_do_antigo = ([medidas(p) for p in word.paragraphs] for word in (novo, antigo))
    medidas_do_antigo[0]["quebra de página antes"] = True  # o antigo não a punha no 1º leito, onde ela não muda nada
    assert medidas_do_novo == medidas_do_antigo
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


@pytest.fixture
def noturno(pasta_dos_plantoes_reais: Path, tmp_path: Path) -> tuple[Path, Path]:
    """O Word novo e o entregue."""
    novo = gerar_do_turno(pasta_dos_plantoes_reais / NOTURNO, tmp_path)
    return novo, pasta_dos_plantoes_reais / ENTREGUE_DO_NOTURNO


@pytest.fixture
def leitos_do_noturno(noturno: tuple[Path, Path]) -> list[tuple[str, list[Any], list[Any]]]:
    """(leito, parágrafos do novo, parágrafos do entregue)."""
    novo, entregue = (paragrafos_por_leito(Document(str(word))) for word in noturno)
    assert list(novo) == list(entregue)
    return [(leito, novo[leito], entregue[leito]) for leito in novo]


def linhas_iguais(novos: list[Any], entregues: list[Any]) -> list[tuple[Any, Any]]:
    """Os parágrafos de mesmo texto, um do novo e um do entregue, na ordem."""
    textos = [linha(p) for p in novos], [linha(p) for p in entregues]
    blocos = SequenceMatcher(None, *textos, autojunk=False).get_matching_blocks()
    return [par for i, j, n in blocos for par in zip(novos[i : i + n], entregues[j : j + n], strict=True)]


def test_linhas_diferentes_do_entregue_estao_todas_explicadas(leitos_do_noturno, pasta_dos_plantoes_reais, toleradas):
    achadas = [
        diferenca
        for leito, novos, entregues in leitos_do_noturno
        for diferenca in linhas_diferentes(leito, [linha(p) for p in novos], [linha(p) for p in entregues])
    ]
    assert sem_explicacao(achadas, pasta_dos_plantoes_reais / REGISTRO, DOCUMENTO, toleradas) == []


def test_fio_recuo_e_quebra_diferentes_do_entregue_estao_explicados(
    leitos_do_noturno, pasta_dos_plantoes_reais, toleradas
):
    achadas = [
        diferenca
        for leito, novos, entregues in leitos_do_noturno
        for diferenca in formatos_diferentes(
            leito, [(medidas(novo), medidas(entregue)) for novo, entregue in linhas_iguais(novos, entregues)]
        )
    ]
    assert sem_explicacao(achadas, pasta_dos_plantoes_reais / REGISTRO, DOCUMENTO, toleradas) == []


def test_numero_de_paginas_diferente_do_entregue_esta_explicado(noturno, pasta_dos_plantoes_reais, tmp_path, toleradas):
    paginas = []
    for lado, word in zip(LADOS, noturno, strict=True):
        (pdf,) = converter_para_pdf([word], tmp_path / lado)
        paginas.append(f"{contar_paginas(pdf)} páginas")
    achadas = linhas_diferentes(TODOS, paginas[:1], paginas[1:])
    assert sem_explicacao(achadas, pasta_dos_plantoes_reais / REGISTRO, DOCUMENTO, toleradas) == []


def test_mesma_folha_e_letra_do_entregue(noturno):
    novo, entregue = (Document(str(word)) for word in noturno)
    assert folha(novo) == folha(entregue)
    for documento in (novo, entregue):
        letras = {formato[1:] for p in documento.paragraphs for _, formato in trechos(p)}
        assert letras == {("Times New Roman", 10.0)}


def test_mesmo_rotulo_em_negrito_no_comeco_das_linhas_iguais(leitos_do_noturno, pasta_dos_plantoes_reais, toleradas):
    achadas = []
    for leito, novos, entregues in leitos_do_noturno:
        pares = [(linha_com_negrito(p), linha_com_negrito(q)) for p, q in linhas_iguais(novos, entregues)]
        achadas += linhas_diferentes(leito, [novo for novo, _ in pares], [entregue for _, entregue in pares])
    assert sem_explicacao(achadas, pasta_dos_plantoes_reais / REGISTRO, DOCUMENTO, toleradas) == []
