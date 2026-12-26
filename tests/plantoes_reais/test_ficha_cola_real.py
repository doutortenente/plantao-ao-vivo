"""A ficha-cola nos plantões reais: igual à do gerador antigo e, contra a entregue, só com diferença já explicada."""

import ast
import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from docx import Document
from ficha_cola.ler_ficha import linhas
from plantoes_reais.diferencas_explicadas import linhas_diferentes, sem_explicacao

from plantao.contrato_do_plantao import ler_plantao
from plantao.documentos.conferir_documentos import conferir_word
from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.paginas_do_pdf import texto_das_paginas
from plantao.ficha_cola.caber_em_uma_folha import ajustar_para_uma_folha
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha
from plantao.ficha_cola.word_da_ficha import gerar_word_da_ficha

pytestmark = pytest.mark.real

PLANTAO = "19-12-26-uti2-not"
FICHA_ENTREGUE = {
    "noturno-19-12": "outputs/19-12-26-uti2-ficha-cola-noturno.pdf",
    "diurno-20-12": "20-12-26-uti2-diurno/outputs/20-12-26-uti2-ficha-cola-diurno.pdf",
}
# "02 (2, 4, 10, True, {'denso': True}) OK": anotações, intercorrências, letra, exame compacto e variante
AJUSTE_DO_GERADOR_ANTIGO = re.compile(r"(\S+) (\(.+\)) (OK|NAO COUBE)")


@dataclass(frozen=True)
class FichaDoTurno:
    turno: Path
    entregue: Path
    word: Path
    pdf: Path
    ajustes: dict[str, AjusteDaFicha]
    nao_couberam: list[str]


@pytest.fixture(scope="module", params=FICHA_ENTREGUE)
def ficha(request, pasta_dos_plantoes_reais, tmp_path_factory) -> FichaDoTurno:
    turno = pasta_dos_plantoes_reais / PLANTAO / request.param
    plantao = ler_plantao(turno / "plantao.json")
    ajustes, nao_couberam = ajustar_para_uma_folha(plantao)
    pasta = tmp_path_factory.mktemp(request.param)
    word = gerar_word_da_ficha(plantao, pasta / "ficha-cola.docx", ajustes)
    (pdf,) = converter_para_pdf([word], pasta)
    entregue = pasta_dos_plantoes_reais / PLANTAO / FICHA_ENTREGUE[request.param]
    return FichaDoTurno(turno, entregue, word, pdf, ajustes, nao_couberam)


# ── contra o gerador antigo ──────────────────────────────────────────────────


def por_leito(word: Path) -> dict[str, list[str]]:
    leitos: dict[str, list[str]] = {}
    textos = linhas(Document(str(word)))
    comecos = [i for i, texto in enumerate(textos) if texto == "LEITO"]
    for comeco, fim in zip(comecos, [*comecos[1:], len(textos)], strict=True):
        leitos[textos[comeco + 1]] = textos[comeco:fim]
    return leitos


def test_texto_de_cada_leito_igual_ao_do_gerador_antigo(ficha: FichaDoTurno):
    (antiga,) = (ficha.turno / "referencia-gerador-antigo").glob("*ficha-cola*.docx")
    assert por_leito(ficha.word) == por_leito(antiga)


def test_ajuste_de_cada_leito_igual_ao_do_gerador_antigo(ficha: FichaDoTurno):
    antigos, nao_couberam = {}, []
    for linha in (ficha.turno / "referencia-gerador-antigo" / "terminal.txt").read_text(encoding="utf-8").splitlines():
        if not (achado := AJUSTE_DO_GERADOR_ANTIGO.fullmatch(linha)):
            continue
        anotacoes, intercorrencias, corpo, compacto, *resto = ast.literal_eval(achado[2])
        variante = resto[0] if resto else {}
        antigos[achado[1]] = AjusteDaFicha(
            corpo, anotacoes, compacto, variante.get("denso", False), variante.get("sn_lado", False)
        )
        assert antigos[achado[1]].linhas_de_intercorrencias == intercorrencias
        if achado[3] != "OK":
            nao_couberam.append(achado[1])
    assert ficha.ajustes == antigos
    assert ficha.nao_couberam == nao_couberam


# ── o arquivo ────────────────────────────────────────────────────────────────


def test_uma_folha_por_leito(ficha: FichaDoTurno):
    comecos = [texto.split()[:2] for texto in texto_das_paginas(ficha.pdf)]
    assert comecos == [["LEITO", leito] for leito in ficha.ajustes]


def test_ficha_passa_na_conferencia(ficha: FichaDoTurno):
    assert conferir_word(ficha.word, evolucao=False) == []


# ── contra a entregue ────────────────────────────────────────────────────────


def linhas_por_leito(pdf: Path) -> dict[str, list[str]]:
    paginas = [[" ".join(linha.split()) for linha in texto.splitlines()] for texto in texto_das_paginas(pdf)]
    return {pagina[1]: [linha for linha in pagina if linha] for pagina in paginas}


def test_diferenca_contra_a_entregue_so_a_ja_explicada(ficha: FichaDoTurno, toleradas):
    """Cada linha a mais, a menos, repetida ou fora da ordem tem de estar em diferencas-explicadas.json, com a causa."""
    gerada, entregue = linhas_por_leito(ficha.pdf), linhas_por_leito(ficha.entregue)
    assert list(gerada) == list(entregue)
    achadas = [diferenca for leito in gerada for diferenca in linhas_diferentes(leito, gerada[leito], entregue[leito])]
    registro = ficha.turno / "diferencas-explicadas.json"
    assert sem_explicacao(achadas, registro, f"ficha-cola do {ficha.turno.name}", toleradas) == []
