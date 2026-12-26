"""Lista os arquivos do plantão para o banco: a entrada, com as páginas, a pasta de saída e o texto dos laudos."""
from pathlib import Path

import dlt
import pymupdf
from dlt.sources.filesystem import filesystem

from pipeline_do_plantao.modelos_da_leitura import ArquivoDeEntrada, ArquivoNaPastaDeSaida, TextoDoLaudo


@dlt.resource(name="arquivos_de_entrada", columns=ArquivoDeEntrada)
def arquivos_de_entrada(pasta_do_plantao: Path):
    entrada = pasta_do_plantao / "inputs"
    yield [{"arquivo": item["relative_path"], "paginas": _contar_paginas(entrada, item)}
           for item in _listar(entrada)] or dlt.mark.materialize_table_schema()


@dlt.resource(name="arquivos_na_pasta_de_saida", columns=ArquivoNaPastaDeSaida)
def arquivos_na_pasta_de_saida(pasta_de_saida: Path):
    yield [{"arquivo": item["file_name"]} for item in _listar(pasta_de_saida)] or dlt.mark.materialize_table_schema()


@dlt.resource(name="textos_dos_laudos", columns=TextoDoLaudo)
def textos_dos_laudos(pasta_do_plantao: Path):
    laudos = pasta_do_plantao / "inputs" / "laudos"
    yield [{"identificador_do_laudo": Path(item["file_name"]).stem, "pagina": numero, "texto": pagina.get_text()}
           for item in _listar(laudos) if _e_pdf(item)
           for numero, pagina in enumerate(pymupdf.open(laudos / item["relative_path"]), start=1)
           ] or dlt.mark.materialize_table_schema()


def _listar(pasta: Path) -> list[dict]:
    return list(filesystem(bucket_url=pasta.resolve().as_uri(), file_glob="**/*"))


def _e_pdf(item: dict) -> bool:
    return item["mime_type"] == "application/pdf"


def _contar_paginas(pasta: Path, item: dict) -> int | None:
    if not _e_pdf(item):
        return None
    with pymupdf.open(pasta / item["relative_path"]) as pdf:
        return pdf.page_count
