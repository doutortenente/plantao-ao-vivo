"""A ficha-cola nos plantões reais: igual à do gerador antigo e, contra a entregue, só com diferença já explicada."""

import ast
import json
import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from docx import Document
from ficha_cola.ler_ficha import linhas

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


def linhas_por_leito(pdf: Path) -> dict[str, set[str]]:
    paginas = [[" ".join(linha.split()) for linha in texto.splitlines()] for texto in texto_das_paginas(pdf)]
    return {pagina[1]: {linha for linha in pagina if linha} for pagina in paginas}


def test_diferenca_contra_a_entregue_so_a_ja_explicada(ficha: FichaDoTurno):
    """Cada linha a mais ou a menos tem de estar em diferencas-explicadas.json, com a causa."""
    explicadas = json.loads((ficha.turno / "diferencas-explicadas.json").read_text(encoding="utf-8"))
    gerada, entregue = linhas_por_leito(ficha.pdf), linhas_por_leito(ficha.entregue)
    assert gerada.keys() == entregue.keys()
    sem_explicacao = []
    for leito in gerada:
        do_leito = [diferenca for diferenca in explicadas if diferenca["leito"] == leito]
        sobram = gerada[leito] - entregue[leito] - {diferenca["gerado"] for diferenca in do_leito}
        faltam = entregue[leito] - gerada[leito] - {diferenca["entregue"] for diferenca in do_leito}
        sem_explicacao += [f"{leito} só na gerada: {linha}" for linha in sorted(sobram)]
        sem_explicacao += [f"{leito} só na entregue: {linha}" for linha in sorted(faltam)]
    assert sem_explicacao == []
