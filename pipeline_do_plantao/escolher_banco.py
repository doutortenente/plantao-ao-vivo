"""Escolhe o banco pelo ambiente e abre o pipeline do dlt nele. Os destinos estão em `.dlt/config.toml`."""
import os
from pathlib import Path

import dlt
import duckdb

RAIZ_DO_REPOSITORIO = Path(__file__).resolve().parent.parent
PASTA_DOS_DADOS = Path.home() / "plantao-ao-vivo-dados"


class FaltaTokenDoMotherDuck(RuntimeError):
    def __init__(self) -> None:
        super().__init__(
            "falta MOTHERDUCK_TOKEN; para rodar no arquivo local, repita o comando com --alvo local")


class MotherDuckNaoAbriu(RuntimeError):
    def __init__(self, erro: duckdb.Error) -> None:
        motivo = ("recusou o MOTHERDUCK_TOKEN, vencido ou inválido; pegue outro"
                  if "authenticat" in str(erro) else f"não abriu ({erro}); tente de novo")
        super().__init__(f"o MotherDuck {motivo}, ou repita o comando com --alvo local")


def alvo() -> str:
    return os.environ.setdefault("ALVO_DO_BANCO", "nuvem")


def abrir_pipeline(esquema: str = "bruto") -> dlt.Pipeline:
    # o dlt e o dbt leem o mesmo ambiente; o dlt procura .dlt/ na pasta atual se não for dito outra coisa
    os.environ.setdefault("DLT_PROJECT_DIR", str(RAIZ_DO_REPOSITORIO))
    os.environ.setdefault("BANCO_NA_NUVEM", "plantao_ao_vivo")
    os.environ.setdefault("ARQUIVO_DO_BANCO", str(PASTA_DOS_DADOS / "banco_do_plantao.duckdb"))
    if alvo() == "nuvem":
        return _abrir_na_nuvem(esquema)
    return _abrir_no_arquivo_local(esquema)


def _abrir_na_nuvem(esquema: str) -> dlt.Pipeline:
    if not os.environ.get("MOTHERDUCK_TOKEN"):
        raise FaltaTokenDoMotherDuck
    banco = os.environ["BANCO_NA_NUVEM"]
    try:  # o dlt e o dbt só criam esquemas; em banco que não existe, a conexão falha
        with duckdb.connect("md:") as nuvem:
            nuvem.execute(f'create database if not exists "{banco}"')
    except duckdb.Error as erro:
        raise MotherDuckNaoAbriu(erro) from erro
    os.environ["DESTINATION__NUVEM__CREDENTIALS__DATABASE"] = banco
    os.environ["DESTINATION__NUVEM__CREDENTIALS__PASSWORD"] = os.environ["MOTHERDUCK_TOKEN"]
    return _pipeline(esquema, PASTA_DOS_DADOS / f"{banco}.estado_do_dlt")


def _abrir_no_arquivo_local(esquema: str) -> dlt.Pipeline:
    arquivo = Path(os.environ["ARQUIVO_DO_BANCO"]).expanduser().resolve()
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    os.environ["ARQUIVO_DO_BANCO"] = os.environ["DESTINATION__LOCAL__CREDENTIALS"] = str(arquivo)
    return _pipeline(esquema, arquivo.with_name(f"{arquivo.stem}.estado_do_dlt"))


def _pipeline(esquema: str, pasta_do_estado: Path) -> dlt.Pipeline:
    return dlt.pipeline(pipeline_name=esquema, destination=alvo(), dataset_name=esquema,
                        pipelines_dir=str(pasta_do_estado))
