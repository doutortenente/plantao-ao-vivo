"""Linha de comando: `plantao <subcomando>`."""

from pathlib import Path
from typing import Annotated

import typer

from plantao.contrato_do_plantao import ContratoInvalido, ler_plantao

RECUSADO = 2

app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)


@app.callback()
def plantao() -> None:
    """Evolução, ficha-cola e admissão do plantão de UTI."""


@app.command()
def validar(
    arquivo: Annotated[Path, typer.Argument(help="JSON do plantão", exists=True, dir_okay=False)],
) -> None:
    """Confere se o JSON do plantão segue o contrato."""
    try:
        ler_plantao(arquivo)
    except ContratoInvalido as recusa:
        for erro in recusa.erros:
            typer.echo(erro)
        raise typer.Exit(RECUSADO) from None
    typer.echo("contrato ok")
