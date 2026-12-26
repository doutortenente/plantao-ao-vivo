"""As duas admissões entregues em 19 e 20/12/2026, regeradas do próprio texto e comparadas com o Word entregue
e com o do gerador antigo."""

from pathlib import Path
from typing import Any

import pytest
from docx import Document
from plantoes_reais.diferencas_explicadas import Toleradas, sem_explicacao
from plantoes_reais.formato_do_word import Letra, folha, formatos_diferentes, medida, medidas, trechos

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
    assert folha(Document(str(gerado))) == folha(Document(str(entregue)))
    assert _medidas_por_paragrafo(gerado) == _medidas_por_paragrafo(entregue)


def test_formato_diferente_do_entregue_esta_explicado(
    gerado: Path, entregue: Path, pasta_dos_plantoes_reais: Path, toleradas: Toleradas
):
    """A linha que não se parte entre páginas, única medida que não é igual."""
    pares = zip(*([_linha_inteira(p) for p in Document(str(w)).paragraphs] for w in (gerado, entregue)), strict=True)
    leito = entregue.stem[-2:]
    registro = pasta_dos_plantoes_reais / PLANTAO / "admissoes-diferencas-explicadas.json"
    assert sem_explicacao(formatos_diferentes(leito, pares), registro, "admissão", toleradas) == []


def _linha_inteira(paragrafo: Any) -> dict[str, Any]:
    return {"não se parte entre páginas": medida(paragrafo, "keep_together")}


def test_mesmo_numero_de_paginas_e_passa_na_conferencia(gerado: Path, entregue: Path, tmp_path: Path):
    assert conferir_admissao(gerado) == []
    (pdf_entregue,) = converter_para_pdf([entregue], tmp_path / "entregue")
    assert contar_paginas(gerado.with_suffix(".pdf")) == contar_paginas(pdf_entregue)


# ── contra o gerador antigo ──────────────────────────────────────────────────


@pytest.fixture
def antigo(entregue: Path, pasta_dos_plantoes_reais: Path) -> Path:
    referencia = pasta_dos_plantoes_reais / PLANTAO / "admissoes-referencia-gerador-antigo"
    if not referencia.is_dir():
        pytest.skip("falta a pasta admissoes-referencia-gerador-antigo/")
    return referencia / entregue.name


def test_igual_a_do_gerador_antigo(gerado: Path, antigo: Path):
    assert _letras_por_paragrafo(gerado) == _letras_por_paragrafo(antigo)
    assert _medidas_por_paragrafo(gerado) == _medidas_por_paragrafo(antigo)
    assert folha(Document(str(gerado))) == folha(Document(str(antigo)))


def test_mesmo_numero_de_paginas_do_gerador_antigo(gerado: Path, antigo: Path, tmp_path: Path):
    paginas = [
        contar_paginas(pdf)
        for nome, word in (("novo", gerado), ("antigo", antigo))
        for pdf in converter_para_pdf([word], tmp_path / nome)
    ]
    assert paginas[0] == paginas[1]


def _letras_por_paragrafo(docx: Path) -> list[list[tuple[str, Letra]]]:
    return [trechos(paragrafo) for paragrafo in Document(str(docx)).paragraphs]


def _medidas_por_paragrafo(docx: Path) -> list[dict[str, Any]]:
    return [medidas(paragrafo) for paragrafo in Document(str(docx)).paragraphs]
