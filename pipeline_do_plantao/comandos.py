"""Comandos `plantao …`. Código de saída 2: algo barrou, e nenhum documento foi gravado."""
import json
import os
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal, NoReturn
from zoneinfo import ZoneInfo

import dlt
import typer
from pydantic import TypeAdapter

from pipeline_do_plantao.ajustar_ficha_a_uma_folha import preencher_ficha
from pipeline_do_plantao.buscar_laudos_no_site import (
    FaltaCampoDoLogin,
    FaltaCredencialDoSite,
    LoginRecusadoPeloSite,
    RegraReprovouABusca,
    SiteNaoRespondeu,
    buscar,
)
from pipeline_do_plantao.calcular_regras_com_dbt import DEPOIS_DE_GERAR, ResultadoDasRegras, calcular
from pipeline_do_plantao.carregar_leitura_no_banco import carregar, tabela_do_bruto
from pipeline_do_plantao.carregar_leitura_no_banco import criar_tabelas as criar_tabelas_do_bruto
from pipeline_do_plantao.conferir_formato_dos_word import formato_dos_word
from pipeline_do_plantao.conferir_leitura import LeituraConferida, ler_pasta
from pipeline_do_plantao.converter_word_em_pdf import FaltaLibreOffice, converter
from pipeline_do_plantao.escolher_banco import (
    PASTA_DOS_DADOS,
    FaltaTokenDoMotherDuck,
    MotherDuckNaoAbriu,
    abrir_pipeline,
)
from pipeline_do_plantao.escrever_mensagem_do_chat import escrever_mensagem
from pipeline_do_plantao.gravar_planilha_de_exames import gravar
from pipeline_do_plantao.ler_tabelas_finais import ler
from pipeline_do_plantao.modelos_da_leitura import ARQUIVOS_DA_LEITURA
from pipeline_do_plantao.preencher_documentos_word import preencher_admissoes, preencher_evolucao
from pipeline_do_plantao.transformar_pdf_em_imagens import gravar_paginas

app = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_show_locals=False)

CONFERENCIA = "conferencia"
SO_O_NECESSARIO_PARA = "+{} --indirect-selection cautious"  # dbt: o modelo, o que ele lê e os testes só disso
O_QUE_BARRA = (FaltaTokenDoMotherDuck, MotherDuckNaoAbriu, FaltaLibreOffice, FaltaCredencialDoSite, FaltaCampoDoLogin,
               LoginRecusadoPeloSite, SiteNaoRespondeu, RegraReprovouABusca)



def _pasta_que_existe(pasta: Path) -> Path:
    if not pasta.is_dir():
        _parar(f"{pasta} não é uma pasta" if pasta.exists() else f"a pasta {pasta} não existe")
    return pasta


def _arquivo_que_existe(arquivo: Path) -> Path:
    if not arquivo.is_file():
        _parar(f"o arquivo {arquivo} não existe")
    return arquivo


PastaDoPlantao = Annotated[Path, typer.Argument(  # `exists=True` do typer responde em inglês
    metavar="PASTA", callback=_pasta_que_existe, help="Pasta do plantão, com inputs/ e leitura/.")]
Alvo = Annotated[Literal["nuvem", "local"], typer.Option(
    envvar="ALVO_DO_BANCO", help="MotherDuck (nuvem) ou arquivo DuckDB (local).")]


@dataclass(frozen=True)
class ResultadoDaRodada:
    """`codigo`: 0 conferida; 2 barrada, sem gravar nada; 3 leito que não coube em 1 folha; 4 formato fora do aprovado."""

    codigo: int
    arquivos: list[Path] = field(default_factory=list)
    erros: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    mensagem: Path | None = None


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
    pdf: Annotated[Path, typer.Argument(callback=_arquivo_que_existe)],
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
    with _parar_se_barrar():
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
    with _parar_se_barrar():
        carregar(_abrir(alvo), leitura, pasta, saida or _saida_padrao(leitura))
    typer.echo(f"{leitura.chave_plantao} carregado")


@app.command("buscar-laudos")
def buscar_laudos(pasta: PastaDoPlantao, alvo: Alvo = "nuvem") -> None:
    """Baixa do Banco de Resultados os laudos que falta ler, em PASTA/inputs/laudos/."""
    leitura = _ler_sem_erros(pasta)
    pacientes = "regras_pacientes_a_pesquisar_no_site"
    with _parar_se_barrar():
        pipeline = _abrir(alvo)
        carregar(pipeline, leitura, pasta, _saida_padrao(leitura))
        _parar_se_reprovou(calcular(leitura.chave_plantao, SO_O_NECESSARIO_PARA.format(pacientes)))
        laudos = buscar(leitura.chave_plantao, ler(pipeline, pacientes, "regras"), pasta)
    _mostrar(laudos)
    typer.echo(f"{len(laudos)} laudos para ler")


@app.command()
def gerar(
    pasta: PastaDoPlantao,
    saida: Annotated[Path | None, typer.Option(
        help="Onde gravar; nunca em PASTA/outputs. Padrão: ~/plantao-ao-vivo-dados/saidas/<plantão>.")] = None,
    alvo: Alvo = "nuvem",
) -> None:
    """Confere a leitura, calcula, grava os documentos com nome novo e os confere. Saída diferente de 0: não entregar."""
    os.environ["ALVO_DO_BANCO"] = alvo
    rodada = gerar_documentos(pasta, saida or _saida_padrao(ler_pasta(pasta)))
    _mostrar([*rodada.arquivos, *filter(None, [rodada.mensagem]), *rodada.avisos])
    if rodada.codigo:
        typer.echo("\n".join(rodada.erros), err=True)
        raise typer.Exit(rodada.codigo)


@app.command("registrar-entrega")
def registrar_entrega(pasta: PastaDoPlantao, alvo: Alvo = "nuvem") -> None:
    """Anota que a última rodada foi entregue: os alertas dela não se repetem, e a próxima diz o que mudou."""
    leitura = _ler_sem_erros(pasta)
    with _parar_se_barrar():
        pipeline = _abrir(alvo)
        criar_tabelas_do_bruto(pipeline)
        _parar_se_reprovou(calcular(leitura.chave_plantao, SO_O_NECESSARIO_PARA.format("documento_textos_a_registrar")))
    textos = ler(pipeline, "documento_textos_a_registrar")
    if not textos:
        _parar("não há rodada conferida depois da última carga da leitura; rode `plantao gerar` antes de registrar")
    pipeline.run(tabela_do_bruto("textos_entregues", textos))
    typer.echo(f"{leitura.chave_plantao}: entrega registrada, versão {textos[0]['versao']}")


def gerar_documentos(pasta_do_plantao: Path, pasta_de_saida: Path) -> ResultadoDaRodada:
    try:
        return _gerar(pasta_do_plantao, pasta_de_saida)
    except O_QUE_BARRA as motivo:
        return ResultadoDaRodada(2, erros=[str(motivo)])


def _gerar(pasta_do_plantao: Path, pasta_de_saida: Path) -> ResultadoDaRodada:
    if pasta_de_saida.resolve().is_relative_to((pasta_do_plantao / "outputs").resolve()):
        return ResultadoDaRodada(2, erros=["a entrega real é só lida; escolha outra --saida"])
    leitura = ler_pasta(pasta_do_plantao)
    if leitura.erros:
        return ResultadoDaRodada(2, erros=leitura.erros)
    pipeline = abrir_pipeline()
    carregar(pipeline, leitura, pasta_do_plantao, pasta_de_saida)
    regras = calcular(leitura.chave_plantao)
    if not regras.ok:
        return ResultadoDaRodada(2, erros=_erros_de(regras))

    nomes = ler(pipeline, "documento_nomes_dos_arquivos")
    avisos = [aviso["texto"] for aviso in ler(pipeline, "documento_avisos")]
    with TemporaryDirectory() as temporaria:
        prontos = Path(temporaria) / "prontos"
        conferencia = prontos / CONFERENCIA
        conferencia.mkdir(parents=True)
        fatos = {"folhas_da_ficha": _preencher_todos(pipeline, nomes, prontos), "formato_dos_documentos": formato_dos_word(
            {prontos / nome["nome"]: nome["documento"] for nome in nomes if nome["extensao"] == "docx"})}
        pipeline.run([tabela_do_bruto(tabela, [linha | {"chave_plantao": leitura.chave_plantao} for linha in linhas])
                      for tabela, linhas in fatos.items()])
        regras = calcular(leitura.chave_plantao, DEPOIS_DE_GERAR)
        if not regras.ok:
            return ResultadoDaRodada(2, erros=_erros_de(regras))
        reprovados = ler(pipeline, "documento_conferencia")
        for nome in nomes:
            if nome["extensao"] == "docx" and nome["documento"] != "ficha":
                gravar_paginas(converter(prontos / nome["nome"], Path(temporaria)), conferencia)
            if nome["extensao"] == "pdf":
                gravar_paginas(prontos / nome["nome"], conferencia)
            if nome["documento"] == "mensagem":
                escrever_mensagem(pipeline, conferencia / nome["nome"])
        ja_existem = _gravar_sem_sobrescrever(prontos, pasta_de_saida)
    if ja_existem:
        return ResultadoDaRodada(2, erros=[f"{arquivo} já existe; nada foi gravado" for arquivo in ja_existem])

    codigo = min((reprovado["codigo_de_saida"] for reprovado in reprovados), default=0)
    if codigo == 0:
        agora = datetime.now(ZoneInfo("America/Sao_Paulo"))
        pipeline.run(tabela_do_bruto("documentos_gerados", [
            {"chave_plantao": leitura.chave_plantao, "documento": nome["documento"], "leito": nome["leito"],
             "versao": nome["versao"], "arquivo": nome["nome"], "gerado_em": agora} for nome in nomes]))
    return ResultadoDaRodada(
        codigo, erros=[reprovado["texto"] for reprovado in reprovados], avisos=avisos,
        arquivos=[pasta_de_saida / nome["nome"] for nome in nomes if nome["documento"] != "mensagem"],
        mensagem=next(pasta_de_saida / CONFERENCIA / nome["nome"] for nome in nomes if nome["documento"] == "mensagem"))


def _preencher_todos(pipeline: dlt.Pipeline, nomes: list[dict], pasta: Path) -> list[dict]:
    """Grava em `pasta` os documentos de `documento_nomes_dos_arquivos` e devolve as folhas de cada leito na ficha."""
    destino = {(nome["documento"], nome["extensao"]): pasta / nome["nome"] for nome in nomes}
    if ("evolucao", "docx") in destino:
        preencher_evolucao(pipeline, destino["evolucao", "docx"])
    preencher_admissoes(pipeline, pasta)
    gravar(pipeline, destino["planilha", "xlsx"])
    if ("ficha", "docx") in destino:
        return preencher_ficha(pipeline, destino["ficha", "docx"])
    return []


def _gravar_sem_sobrescrever(prontos: Path, destino: Path) -> list[Path]:
    """Copia tudo de `prontos` para `destino`, ou nada: se algum nome já existe lá, só devolve quais."""
    arquivos = {arquivo: destino / arquivo.relative_to(prontos) for arquivo in prontos.rglob("*") if arquivo.is_file()}
    if ja_existem := [novo for novo in arquivos.values() if novo.exists()]:
        return ja_existem
    for arquivo, novo in arquivos.items():
        novo.parent.mkdir(parents=True, exist_ok=True)
        with novo.open("xb") as gravado:
            gravado.write(arquivo.read_bytes())
    return []


def _saida_padrao(leitura: LeituraConferida) -> Path:
    return PASTA_DOS_DADOS / "saidas" / leitura.chave_plantao


def _erros_de(regras: ResultadoDasRegras) -> list[str]:
    return [] if regras.ok else regras.erros or [str(regras.excecao)]


def _parar_se_reprovou(regras: ResultadoDasRegras) -> None:
    if not regras.ok:
        _parar("\n".join(_erros_de(regras)))


def _mostrar(linhas: Iterable[Path | str]) -> None:
    for linha in linhas:
        typer.echo(linha)


def _ler_sem_erros(pasta: Path) -> LeituraConferida:
    leitura = ler_pasta(pasta)
    if leitura.erros:
        _parar("\n".join([*leitura.erros, f"{len(leitura.erros)} erros"]))
    return leitura


def _abrir(alvo: str) -> dlt.Pipeline:
    os.environ["ALVO_DO_BANCO"] = alvo
    return abrir_pipeline()


@contextmanager
def _parar_se_barrar() -> Iterator[None]:
    try:
        yield
    except O_QUE_BARRA as motivo:
        _parar(str(motivo))


def _parar(mensagem: str) -> NoReturn:
    typer.echo(mensagem, err=True)
    raise typer.Exit(2)
