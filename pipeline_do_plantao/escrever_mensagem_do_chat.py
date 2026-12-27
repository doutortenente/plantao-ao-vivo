"""Preenche `modelos_texto/mensagem_do_chat.md.j2` com a tabela `documento_mensagem`, que o dbt deixa pronta."""
from pathlib import Path

import dlt
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from pipeline_do_plantao.escolher_banco import RAIZ_DO_REPOSITORIO
from pipeline_do_plantao.ler_tabelas_finais import ler

MODELOS_DE_TEXTO = Environment(loader=FileSystemLoader(RAIZ_DO_REPOSITORIO / "modelos_texto"), undefined=StrictUndefined,
                               trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True)


def escrever_mensagem(pipeline: dlt.Pipeline, erros: list[str], destino: Path) -> Path:
    """`erros` é o que a conferência dos documentos achou: com algum, a mensagem começa por "Não entregar ainda"."""
    modelo = MODELOS_DE_TEXTO.get_template("mensagem_do_chat.md.j2")
    destino.write_text(modelo.render(linhas=ler(pipeline, "documento_mensagem"), erros=erros), encoding="utf-8")
    return destino
