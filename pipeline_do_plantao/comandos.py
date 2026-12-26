"""Comandos `plantao …`. Código de saída 2: a leitura ou a falta de token barrou, e nada foi gravado no banco."""
import json
import os
from pathlib import Path
from typing import Annotated, Literal, NoReturn

import dlt
import typer
from pydantic import TypeAdapter

from pipeline_do_plantao.carregar_leitura_no_banco import carregar
from pipeline_do_plantao.carregar_leitura_no_banco import criar_tabelas as criar_tabelas_do_bruto
from pipeline_do_plantao.conferir_leitura import LeituraConferida, ler_pasta
from pipeline_do_plantao.escolher_banco import PASTA_DOS_DADOS, FaltaTokenDoMotherDuck, abrir_pipeline
from pipeline_do_plantao.modelos_da_leitura import ARQUIVOS_DA_LEITURA
from pipeline_do_plantao.transformar_pdf_em_imagens import gravar_paginas

app = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_show_locals=False)

PastaDoPlantao = Annotated[Path, typer.Argument(metavar="PASTA", help="Pasta do plantão, com inputs/ e leitura/.")]
Alvo = Annotated[Literal["nuvem", "local"], typer.Option(
    envvar="ALVO_DO_BANCO", help="MotherDuck (nuvem) ou arquivo DuckDB (local).")]


@app.command()
def formulario(pasta: PastaDoPlantao) -> None:
    """Grava o JSON Schema de cada arquivo da leitura em PASTA/leitura/formularios/."""
    destino = pasta / "leitura" / "formularios"
    destino.mkdir(parents=True, exist_ok=True)
    for nome, modelo in ARQUIVOS_DA_LEITURA.items():
        esquema = TypeAdapter(list[modelo]).json_schema()
        (destino / f"{nome}.json").write_text(json.dumps(esquema, ensure_ascii=False, indent=2), encoding="utf-8")
    typer.echo(f"{len(ARQUIVOS_DA_LEITURA)} formulários em {destino}")


@app.command("conferir-leitura")
def conferir_leitura(pasta: PastaDoPlantao) -> None:
    """Valida os JSON de PASTA/leitura/ e lista os erros."""
    _ler_sem_erros(pasta)
    typer.echo("0 erros")


@app.command()
def paginas(
    pdf: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
    destino: Path,
    dpi: int = 150,
    pagina: Annotated[list[int] | None, typer.Option(help="Página, a partir de 1; pode repetir. Padrão: todas.")] = None,
    recorte: Annotated[tuple[float, float, float, float] | None, typer.Option(
        help="x0 y0 x1 y1 em pontos: pixel da imagem de 150 dpi x 0,48.")] = None,
) -> None:
    """Grava páginas do PDF em PNG."""
    for imagem in gravar_paginas(pdf, destino, dpi, pagina, recorte):
        typer.echo(imagem)


@app.command("criar-tabelas")
def criar_tabelas(alvo: Alvo = "nuvem") -> None:
    """Cria vazias todas as tabelas do esquema bruto, sem ler plantão nenhum."""
    criar_tabelas_do_bruto(_abrir(alvo))
    typer.echo("tabelas criadas")


@app.command("carregar-leitura")
def carregar_leitura(
    pasta: PastaDoPlantao,
    saida: Annotated[Path | None, typer.Option(help="Pasta de saída do plantão, só listada.")] = None,
    alvo: Alvo = "nuvem",
) -> None:
    """Confere a leitura e carrega no esquema bruto, sem gerar documento."""
    leitura = _ler_sem_erros(pasta)
    carregar(_abrir(alvo), leitura, pasta, saida or PASTA_DOS_DADOS / "saidas" / leitura.chave_plantao)
    typer.echo(f"{leitura.chave_plantao} carregado")


def _ler_sem_erros(pasta: Path) -> LeituraConferida:
    leitura = ler_pasta(pasta)
    if leitura.erros:
        _parar("\n".join([*leitura.erros, f"{len(leitura.erros)} erros"]))
    return leitura


def _abrir(alvo: str) -> dlt.Pipeline:
    os.environ["ALVO_DO_BANCO"] = alvo
    try:
        return abrir_pipeline()
    except FaltaTokenDoMotherDuck as falta:
        _parar(str(falta))


def _parar(mensagem: str) -> NoReturn:
    typer.echo(mensagem, err=True)
    raise typer.Exit(2)
