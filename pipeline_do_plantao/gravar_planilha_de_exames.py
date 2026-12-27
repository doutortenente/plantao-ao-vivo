"""Grava a planilha de exames da internação com o XlsxWriter.

Cada célula vem pronta do dbt: aba, posição, valor, formato e altura da linha. Aqui só se chama a biblioteca.
"""
from collections.abc import Mapping
from pathlib import Path

import dlt
from xlsxwriter import Workbook
from xlsxwriter.format import Format
from xlsxwriter.worksheet import Worksheet

from pipeline_do_plantao.ler_tabelas_finais import ler

TEXTO_FICA_TEXTO = {"strings_to_formulas": False, "strings_to_urls": False}
PAPEL_A4 = 9
SEM_GRADE_NA_TELA_NEM_NO_PAPEL = 2


def gravar(pipeline: dlt.Pipeline, destino: Path) -> Path:
    with Workbook(destino, TEXTO_FICA_TEXTO) as planilha:
        formatos = {_chave_do_formato(formato): planilha.add_format(_preenchidas(formato["propriedades"]))
                    for formato in ler(pipeline, "documento_planilha_formato")}
        abas = {aba["aba"]: _abrir_aba(planilha, aba) for aba in ler(pipeline, "documento_planilha_abas")}
        for faixa in ler(pipeline, "documento_planilha_colunas"):
            abas[faixa["aba"]].set_column_pixels(faixa["primeira"], faixa["ultima"], faixa["largura_em_pixels"])
        for bloco in ("resumo", "exames", "culturas", "pendentes"):
            for celula in ler(pipeline, f"documento_planilha_{bloco}"):
                _escrever(abas[celula["aba"]], celula, formatos[_chave_do_formato(celula)])
    return destino


def _abrir_aba(planilha: Workbook, aba: Mapping) -> Worksheet:
    folha = planilha.add_worksheet(aba["aba"])
    folha.freeze_panes(aba["celula_do_painel"])
    folha.hide_gridlines(SEM_GRADE_NA_TELA_NEM_NO_PAPEL)
    folha.set_paper(PAPEL_A4)
    folha.set_landscape()
    folha.fit_to_pages(1, 0)  # uma folha de largura e quantas precisar de altura
    return folha


def _escrever(folha: Worksheet, celula: Mapping, formato: Format) -> None:
    linha, coluna, ultima = celula["linha"], celula["coluna"], celula["ultima_coluna"]
    valor = celula["texto"] if celula["numero"] is None else celula["numero"]
    if celula["altura"] is not None:
        folha.set_row(linha, celula["altura"])
    if ultima > coluna:
        folha.merge_range(linha, coluna, linha, ultima, valor, formato)
    else:
        folha.write(linha, coluna, valor, formato)


def _chave_do_formato(linha: Mapping) -> tuple[str, str | None, str | None]:
    return linha["elemento"], linha["cor_do_fundo"], linha["formato_do_numero"]


def _preenchidas(propriedades: Mapping) -> dict:
    return {nome: valor for nome, valor in propriedades.items() if valor is not None}
