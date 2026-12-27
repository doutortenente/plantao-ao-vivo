"""Preenche os modelos de `modelos_word/` com as tabelas do esquema `documentos`.

O texto e o negrito vêm prontos do dbt; fonte, espaço e fio são dos estilos do modelo.
"""
from collections.abc import Iterable, Mapping
from pathlib import Path

import dlt
from docxtpl import DocxTemplate, RichText

from pipeline_do_plantao.escolher_banco import RAIZ_DO_REPOSITORIO
from pipeline_do_plantao.ler_tabelas_finais import ler

MODELOS = RAIZ_DO_REPOSITORIO / "modelos_word"
TAMANHO_DO_ESTILO = {"corpo": None}


def texto_com_negrito(partes: Iterable[Mapping], tamanhos: Mapping[str, int | None]) -> RichText:
    """`tamanhos` em meios pontos, por nome de tamanho da parte; None deixa o do estilo do parágrafo."""
    texto = RichText()
    for parte in partes:
        texto.add(parte["texto"], bold=parte["negrito"], size=tamanhos[parte["tamanho"]],
                  style="Caixa" if parte["caixa"] else None)
    return texto


def preencher_evolucao(pipeline: dlt.Pipeline, destino: Path) -> Path:
    linhas = [linha | {"partes": texto_com_negrito(linha["partes"], TAMANHO_DO_ESTILO)}
              for linha in ler(pipeline, "documento_evolucao_linhas")]
    pacientes = [cabecalho | {"linhas": [linha for linha in linhas if linha["leito"] == cabecalho["leito"]]}
                 for cabecalho in ler(pipeline, "documento_evolucao_cabecalho")]
    return _preencher("evolucao.docx", {"pacientes": pacientes}, destino)


def _preencher(modelo: str, contexto: dict, destino: Path) -> Path:
    documento = DocxTemplate(MODELOS / modelo)
    documento.render(contexto, autoescape=True)
    documento.save(destino)
    return destino
