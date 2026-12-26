"""O Word da ficha-cola: uma folha por leito, preenchida sobre modelos/modelo-ficha-cola.docx.

A aparência (faixas, fios, caixas, colunas, linha sim/linha não) está desenhada no modelo. Nele, os estilos com base
em "Ficha" são os que mudam com o ajuste do leito, e cada um tem "<estilo> (9,5)" e "<estilo> (9)", os tamanhos
menores. O contexto já traz o estilo de letra do tamanho certo; aqui muda o dos parágrafos.
"""

from collections.abc import Iterator, Mapping
from io import BytesIO
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as Documento
from docx.shared import Cm, Pt
from docx.styles.style import ParagraphStyle
from docx.table import Table
from docx.text.paragraph import Paragraph
from docxtpl import DocxTemplate  # type: ignore[import-untyped]
from jinja2 import Environment, StrictUndefined
from lxml import etree  # type: ignore[import-untyped]

from plantao.clinica.calcular_leito import calcular_leito, preparar_plantao
from plantao.contrato_do_plantao import Plantao
from plantao.documentos.formato_do_papel import MARGEM_DE_BAIXO_DA_FICHA_CM, TAMANHO_DO_CORPO
from plantao.ficha_cola.contexto_da_ficha import AjusteDaFicha, contexto_do_leito

MODELO = Path(__file__).parents[1] / "modelos" / "modelo-ficha-cola.docx"
FAMILIA_QUE_MUDA_COM_O_AJUSTE = "Ficha"
PRIMEIRO_PARAGRAFO_DA_FOLHA = "Folha nova"

# Variante densa: teto do espaço antes e depois de cada parágrafo, em pontos.
MAXIMO_ANTES_NA_DENSA = 2
MAXIMO_DEPOIS_NA_DENSA = 0.5


class _ModeloComGrades(DocxTemplate):
    def fix_tables(self, xml: str) -> Any:
        """Sem o acerto de colunas do docxtpl: ele conta as células das grades de dentro como se fossem da tabela de
        fora e estreita as três colunas da folha."""
        return etree.fromstring(xml)


def gerar_word_da_ficha(
    plantao: Plantao, caminho: Path, ajustes: Mapping[str, AjusteDaFicha] | None = None, *, folga_no_pe_cm: float = 0
) -> Path:
    """Grava a ficha e devolve o caminho. `ajustes` é por número do leito; `folga_no_pe_cm` só serve para medir."""
    preparado, _ = preparar_plantao(plantao)
    ajuste_por_leito = [(ajustes or {}).get(leito.leito, AjusteDaFicha()) for leito in preparado.leitos]
    contextos = [
        contexto_do_leito(leito, preparado.meta, calcular_leito(leito, preparado.meta), ajuste)
        for leito, ajuste in zip(preparado.leitos, ajuste_por_leito, strict=True)
    ]
    documento = _preencher_modelo(contextos)
    densos = [
        ajuste.denso if leito.ficha.denso is None else leito.ficha.denso
        for leito, ajuste in zip(preparado.leitos, ajuste_por_leito, strict=True)
    ]
    estilos = _EstilosDoModelo(documento)
    for folha, ajuste, denso in zip(_folhas(documento), ajuste_por_leito, densos, strict=True):
        for paragrafo in folha:
            _ajustar_paragrafo(paragrafo, estilos, ajuste.corpo, denso)
    documento.sections[0].bottom_margin = Cm(MARGEM_DE_BAIXO_DA_FICHA_CM + folga_no_pe_cm)
    documento.save(str(caminho))
    return caminho


def _preencher_modelo(contextos: list[dict[str, Any]]) -> Documento:
    modelo = _ModeloComGrades(MODELO)
    modelo.render({"leitos": contextos}, Environment(undefined=StrictUndefined), autoescape=True)
    preenchido = BytesIO()
    modelo.save(preenchido)
    return Document(preenchido)


class _EstilosDoModelo:
    """Os estilos pelo nome, lidos uma vez: buscar um por um a cada parágrafo é o que mais demora no python-docx."""

    def __init__(self, documento: Documento):
        self._por_nome = {estilo.name: estilo for estilo in documento.styles}
        self.mudam_com_o_ajuste = {
            nome
            for nome, estilo in self._por_nome.items()
            if isinstance(estilo, ParagraphStyle)
            and estilo.base_style is not None
            and estilo.base_style.name == FAMILIA_QUE_MUDA_COM_O_AJUSTE
        }

    def no_tamanho(self, nome: str, corpo: float) -> Any:
        """O estilo no tamanho pedido; o de tamanho fixo (número do leito, linha de anotação) é o mesmo."""
        return self._por_nome.get(f"{nome} ({corpo:g})".replace(".", ","), self._por_nome[nome])


def _folhas(documento: Documento) -> list[list[Paragraph]]:
    """Os parágrafos de cada leito, inclusive os de dentro das tabelas."""
    folhas: list[list[Paragraph]] = []
    for bloco in documento.iter_inner_content():
        comeca_folha = isinstance(bloco, Paragraph) and bloco.style and bloco.style.name == PRIMEIRO_PARAGRAFO_DA_FOLHA
        if comeca_folha or not folhas:
            folhas.append([])
        folhas[-1] += [bloco] if isinstance(bloco, Paragraph) else _paragrafos_da_tabela(bloco)
    return folhas


def _paragrafos_da_tabela(tabela: Table) -> Iterator[Paragraph]:
    for linha in tabela.rows:
        for celula in linha.cells:
            for bloco in celula.iter_inner_content():
                if isinstance(bloco, Table):
                    yield from _paragrafos_da_tabela(bloco)
                else:
                    yield bloco


def _ajustar_paragrafo(paragrafo: Paragraph, estilos: _EstilosDoModelo, corpo: float, denso: bool) -> None:
    estilo = paragrafo.style
    if estilo is None or estilo.name is None or estilo.name not in estilos.mudam_com_o_ajuste:
        return
    if not paragrafo.text:
        paragrafo.style = "Normal"  # a célula em branco não muda de altura com o corpo do leito
        return
    if denso:
        do_estilo, do_paragrafo = estilo.paragraph_format, paragrafo.paragraph_format
        do_paragrafo.space_before = min(do_estilo.space_before or Pt(0), Pt(MAXIMO_ANTES_NA_DENSA))
        do_paragrafo.space_after = min(do_estilo.space_after or Pt(0), Pt(MAXIMO_DEPOIS_NA_DENSA))
        do_paragrafo.line_spacing = 1.0
    if corpo != TAMANHO_DO_CORPO:
        paragrafo.style = estilos.no_tamanho(estilo.name, corpo)
