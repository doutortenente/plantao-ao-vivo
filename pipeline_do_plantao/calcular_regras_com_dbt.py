"""Roda o `dbt build` no banco escolhido e devolve os erros com a mensagem de cada regra.

A conta e a regra estão em `regras_em_sql/`. O build roda seed, modelo e teste na ordem do grafo, e o teste que reprova
pula o que vem depois dele: é o que impede gerar documento de uma leitura com erro.
"""
import json
from dataclasses import dataclass, field

import dlt
from dbt.artifacts.schemas.results import NodeResult, NodeStatus
from dbt.cli.main import dbtRunner

from pipeline_do_plantao.escolher_banco import RAIZ_DO_REPOSITORIO, abrir_pipeline, alvo

PROJETO_DBT = RAIZ_DO_REPOSITORIO / "regras_em_sql"
DEPOIS_DE_GERAR = "tag:depois_de_gerar"
FORA_DO_GERAR = (DEPOIS_DE_GERAR, "tag:antes_de_buscar")
SEM_LINHAS_NA_TELA = ("--log-level", "none", "--log-level-file", "debug")  # o registro inteiro fica em regras_em_sql/logs/


@dataclass
class ResultadoDasRegras:
    ok: bool
    erros: list[str] = field(default_factory=list)
    excecao: BaseException | None = None


def calcular(chave_plantao: str, selecao: str | None = None) -> ResultadoDasRegras:
    """Sem `selecao`, tudo menos o que vem depois de gravar os documentos e o que só vale para a busca de laudos.

    Com `ok` falso, não ler as tabelas: as que foram puladas ainda têm o plantão da rodada anterior.
    """
    pipeline = abrir_pipeline()  # também preenche o ambiente que o profiles.yml lê
    escolha = ["--select", *selecao.split()] if selecao else ["--exclude", *FORA_DO_GERAR]
    rodada = dbtRunner().invoke([
        "build", "--project-dir", str(PROJETO_DBT), "--profiles-dir", str(PROJETO_DBT), "--target", alvo(),
        "--vars", json.dumps({"chave_plantao": chave_plantao}), *SEM_LINHAS_NA_TELA, *escolha])
    erros = [mensagem for resultado in getattr(rodada.result, "results", [])
             for mensagem in _mensagens(pipeline, resultado)]
    return ResultadoDasRegras(ok=rodada.success, erros=erros, excecao=rodada.exception)


def _mensagens(pipeline: dlt.Pipeline, resultado: NodeResult) -> list[str]:
    if resultado.status == NodeStatus.Fail and resultado.node.name.startswith("erro_"):
        # a mensagem é a coluna `mensagem`; no teste `unique` do dbt, a expressão que se repetiu
        with pipeline.sql_client() as banco, banco.execute_query(
                f"select columns('^(mensagem|unique_field)$') from {resultado.node.relation_name}") as linhas:
            return [mensagem for (mensagem,) in linhas.fetchall()]
    if resultado.status in (NodeStatus.Fail, NodeStatus.Error):
        return [f"{resultado.node.name}: {resultado.message}"]
    return []
