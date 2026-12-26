"""Linha de comando: `plantao <subcomando>`."""

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from plantao.admissao.word_da_admissao import NotaRecusada, conferir_admissao, gerar_word_da_admissao
from plantao.clinica.regras_do_plantao import validar_plantao
from plantao.documentos.paginas_do_pdf import contar_paginas
from plantao.entrega.gerar_entrega import gerar_entrega
from plantao.exames.planilha_de_exames import gerar_planilha_de_exames
from plantao.exames.serie_de_72h import series_do_painel
from plantao.material.ler_evolucao_anterior import CodificacaoDesconhecida
from plantao.material.organizar_material import ARQUIVO_DO_INVENTARIO
from plantao.material.organizar_material import organizar_material as organizar_pasta

RECUSADO = 2
REPROVADO = 4

app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)


@app.callback()
def plantao() -> None:
    """Evolução, ficha-cola e admissão do plantão de UTI."""


ArquivoDoPlantao = Annotated[Path, typer.Argument(help="JSON do plantão", exists=True, dir_okay=False)]


@app.command()
def gerar(
    arquivo: ArquivoDoPlantao,
    saida: Annotated[Path, typer.Option("--saida", help="Pasta da entrega", file_okay=False)] = Path("saida"),
    sem_ajuste: Annotated[bool, typer.Option("--sem-ajuste", help="Não encolhe a ficha-cola, só mede")] = False,
) -> None:
    """Evolução, ficha-cola e rascunho do chat. Sai 0 ok, 2 recusado, 3 leito não coube em 1 folha, 4 reprovado."""
    entrega = gerar_entrega(_ler_json_do_plantao(arquivo), saida, ajustar=not sem_ajuste)
    typer.echo(entrega.relatorio)
    raise typer.Exit(entrega.codigo)


@app.command()
def validar(arquivo: ArquivoDoPlantao) -> None:
    """Confere o JSON do plantão: o contrato e as regras clínicas que cruzam campos."""
    erros, avisos = validar_plantao(_ler_json_do_plantao(arquivo))
    for erro in erros:
        typer.echo(erro)
    for aviso in avisos:
        typer.echo(f"aviso: {aviso}")
    if erros:
        raise typer.Exit(RECUSADO)
    typer.echo("Validação: OK")


@app.command()
def admissao(
    nota: Annotated[Path, typer.Argument(help="Texto da nota (UTF-8)", exists=True, dir_okay=False)],
    pasta: Annotated[Path, typer.Argument(help="Pasta do Word; o nome sai do cabeçalho", file_okay=False)],
) -> None:
    """Word da nota de admissão, com o PDF e a conferência."""
    try:
        docx = gerar_word_da_admissao(_ler_texto(nota), pasta)
    except NotaRecusada as recusa:
        typer.echo(str(recusa))
        raise typer.Exit(RECUSADO) from None
    typer.echo(str(docx))
    erros = conferir_admissao(docx)
    for erro in erros:
        typer.echo(erro)
    pdf = docx.with_suffix(".pdf")
    if pdf.is_file():
        paginas = contar_paginas(pdf)
        lembrete = ": o plano tem de estar inteiro na 2ª" if paginas > 1 else ""
        typer.echo(f"{paginas} página(s){lembrete}")
    if erros:
        raise typer.Exit(REPROVADO)


@app.command()
def organizar_material(
    entrada: Annotated[Path, typer.Argument(help="Pasta com o material do plantão", exists=True, file_okay=False)],
    saida: Annotated[Path, typer.Option(help="Pasta das imagens, dos textos e do inventário")] = Path("saida/preparo"),
) -> None:
    """Passa as folhas para imagem, lê a evolução anterior e faz o inventário do material."""
    try:
        inventario = organizar_pasta(entrada, saida)
    except CodificacaoDesconhecida as falha:
        raise _recusar_codificacao(falha.arquivo) from None
    for item in inventario.arquivos:
        paginas = f", {item.paginas} pág." if item.paginas else ""
        leitos = f", leitos {', '.join(item.leitos)}" if item.leitos else ""
        typer.echo(f"{item.arquivo}: {item.tipo}{paginas}{leitos}")
    for aviso in inventario.avisos:
        typer.echo(f"aviso: {aviso}")
    typer.echo(f"inventário: {saida / ARQUIVO_DO_INVENTARIO}")


ArquivoDoPainel = Annotated[
    Path, typer.Argument(help="JSON do painel de exames (exames-laboratorio/)", exists=True, dir_okay=False)
]


@app.command("serie-72h")
def serie_72h(
    painel: ArquivoDoPainel,
    em_json: Annotated[bool, typer.Option("--json", help="Saída em JSON, para o bloco `ficha` do plantão")] = False,
) -> None:
    """Laboratório seriado de 72 h da ficha-cola, por leito."""
    blocos, avisos = series_do_painel(_ler_painel(painel, "valores"))
    for aviso in avisos:
        typer.echo(f"aviso: {aviso}", err=True)
    if em_json:
        typer.echo(json.dumps(blocos, ensure_ascii=False, indent=1))
        return
    for leito, bloco in blocos.items():
        if bloco:
            typer.echo("\n  ".join([f"== {leito}  {bloco['lab_titulo']}", *bloco["lab"]]))


@app.command("planilha-exames")
def planilha_exames(
    painel: ArquivoDoPainel,
    saida: Annotated[Path, typer.Option("--saida", help="Planilha a gravar (.xlsx)", dir_okay=False)],
) -> None:
    """Planilha dos exames da internação: Resumo e uma aba por leito."""
    ficaram_fora = gerar_planilha_de_exames(_ler_painel(painel, "exames"), saida)
    if ficaram_fora:
        typer.echo("fora da planilha: " + "; ".join(ficaram_fora), err=True)
    typer.echo(str(saida))


def _ler_texto(arquivo: Path) -> str:
    try:
        return arquivo.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise _recusar_codificacao(arquivo) from None


def _recusar_codificacao(arquivo: Path) -> typer.Exit:
    typer.echo(f"{arquivo.name} não está em UTF-8: salve de novo em UTF-8")
    return typer.Exit(RECUSADO)


def _ler_json_do_plantao(arquivo: Path) -> Any:
    texto = _ler_texto(arquivo)
    try:
        return json.loads(texto)
    except json.JSONDecodeError as falha:
        typer.echo(f"o arquivo não é um JSON válido (linha {falha.lineno}, coluna {falha.colno})")
        raise typer.Exit(RECUSADO) from None


def _ler_painel(arquivo: Path, campo_do_paciente: str) -> dict[str, Any]:
    try:
        painel = json.loads(arquivo.read_text(encoding="utf-8"))
        faltando = [paciente["nome"] for paciente in painel["pacientes"] if campo_do_paciente not in paciente]
    except (ValueError, KeyError, TypeError) as erro:
        typer.echo(f"{arquivo} não é o painel de exames: {erro!r}", err=True)
        raise typer.Exit(RECUSADO) from None
    if faltando:
        typer.echo(f"painel sem `{campo_do_paciente}` de {', '.join(faltando)}", err=True)
        raise typer.Exit(RECUSADO)
    return painel
