"""Preenche a ficha-cola e aperta cada leito só o que precisa para caber em 1 folha.

As tentativas vêm do dbt, da mais arejada para a mais apertada, em `documento_ficha_variantes`. Todos os leitos são
medidos juntos: um Word preenchido e uma conversão em PDF por volta.
"""
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from itertools import accumulate
from pathlib import Path
from tempfile import TemporaryDirectory

import dlt
import pymupdf
from docx.shared import Cm
from docxtpl import DocxTemplate, RichTextParagraph

from pipeline_do_plantao.converter_word_em_pdf import converter
from pipeline_do_plantao.ler_tabelas_finais import ler
from pipeline_do_plantao.preencher_documentos_word import MODELOS, texto_com_negrito

SECOES = ("controles", "balanco", "exames", "prescricao", "quadros")
COMECO_DA_FOLHA = "LEITO"


def preencher_ficha(pipeline: dlt.Pipeline, destino: Path) -> list[dict]:
    """Grava o Word em `destino` e o PDF ao lado, e devolve as linhas de `bruto.folhas_da_ficha`: é o dbt que reprova."""
    linhas_das_secoes = {secao: ler(pipeline, f"documento_ficha_{secao}") for secao in SECOES}
    pacientes = [
        cabecalho | {secao: [linha for linha in linhas if linha["leito"] == cabecalho["leito"]]
                     for secao, linhas in linhas_das_secoes.items()}
        for cabecalho in ler(pipeline, "documento_ficha_cabecalho")]
    leitos = [paciente["leito"] for paciente in pacientes]
    variantes = ler(pipeline, "documento_ficha_variantes")
    mais_apertada_do_grupo = {variante["grupo"]: variante for variante in variantes}

    with TemporaryDirectory() as pasta:
        def transbordam(escolhidas: Mapping[str, dict]) -> set[str]:
            medida = Path(pasta) / "medida.docx"
            _preencher(pacientes, escolhidas, medida, Cm(variantes[0]["folga_da_medicao_em_cm"]))
            folhas = _folhas_por_leito(converter(medida, medida.parent), leitos)
            return {leito for leito in leitos if folhas[leito] > 1}

        # primeiro o grupo em que o leito cabe, medido pela variante mais apertada; depois, a mais arejada desse grupo
        limites, nao_couberam = _primeira_que_cabe(
            {leito: list(mais_apertada_do_grupo.values()) for leito in leitos}, transbordam)
        escolhidas, _ = _primeira_que_cabe(
            {leito: [limite] if leito in nao_couberam else
             [variante for variante in variantes if variante["grupo"] == limite["grupo"]]
             for leito, limite in limites.items()}, transbordam)

    _preencher(pacientes, escolhidas, destino)
    folhas = _folhas_por_leito(converter(destino, destino.parent), leitos)
    return [{"arquivo": destino.name, "leito": leito, "variante": variante["ordem"], "folhas": folhas[leito],
             "coube_com_folga": leito not in nao_couberam} for leito, variante in escolhidas.items()]


def paragrafo(partes: Iterable[Mapping], estilo: str, variante: Mapping) -> RichTextParagraph:
    """Chamada pelo modelo Word, que diz o estilo de cada linha; a variante dá os tamanhos e o par "Denso" do estilo."""
    linha = RichTextParagraph()
    linha.add(texto_com_negrito(partes, variante["tamanhos"]), parastyle=estilo + variante["sufixo_do_estilo"])
    return linha


def _preencher(pacientes: list[dict], variante_do_leito: Mapping[str, dict], destino: Path, folga: int = 0) -> None:
    documento = DocxTemplate(MODELOS / "ficha_cola.docx")
    documento.render({"pacientes": [paciente | {"variante": variante_do_leito[paciente["leito"]]} for paciente in pacientes],
                      "paragrafo": paragrafo}, autoescape=True)
    documento.docx.sections[0].bottom_margin += folga
    documento.save(destino)


def _primeira_que_cabe(tentativas: Mapping[str, list[dict]],
                       transbordam: Callable[[Mapping[str, dict]], set[str]]) -> tuple[dict[str, dict], set[str]]:
    """Para cada leito, a primeira tentativa que cabe em 1 folha, e os que não couberam em nenhuma (ficam na última)."""
    posicao = dict.fromkeys(tentativas, 0)
    while True:
        escolhidas = {leito: tentativas[leito][atual] for leito, atual in posicao.items()}
        sobraram = transbordam(escolhidas)
        avancam = {leito for leito in sobraram if posicao[leito] + 1 < len(tentativas[leito])}
        if not avancam:
            return escolhidas, sobraram
        posicao |= {leito: posicao[leito] + 1 for leito in avancam}


def _folhas_por_leito(pdf: Path, leitos: list[str]) -> dict[str, int]:
    """A página que não começa pela caixa do leito é sobra do leito anterior."""
    with pymupdf.open(pdf) as paginas:
        folha_de = list(accumulate(pagina.get_text().startswith(COMECO_DA_FOLHA) for pagina in paginas))
    if folha_de[0] != 1 or folha_de[-1] != len(leitos):
        raise RuntimeError(f"{pdf.name}: {folha_de[-1]} folha(s) com a caixa do leito para {len(leitos)} leito(s)")
    return {leitos[numero - 1]: folhas for numero, folhas in Counter(folha_de).items()}
