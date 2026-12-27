"""Carrega a leitura conferida e a lista de arquivos no esquema `bruto`, pelo dlt.

O plantão recarregado substitui as próprias linhas (`merge` por `chave_plantao`). Tabela sem linhas é criada vazia,
para o dbt achá-la; as linhas antigas dela ficam, com o `_dlt_load_id` da carga anterior.
"""
from pathlib import Path

import dlt
from dlt.extract import DltResource
from pydantic import BaseModel

from pipeline_do_plantao.conferir_leitura import LeituraComErros, LeituraConferida
from pipeline_do_plantao.listar_arquivos_do_plantao import (
    arquivos_de_entrada,
    arquivos_na_pasta_de_saida,
    textos_dos_laudos,
)
from pipeline_do_plantao.modelos_da_leitura import (
    ARQUIVOS_DA_LEITURA,
    ARQUIVOS_DA_SEGUNDA_LEITURA,
    TABELAS_DO_PIPELINE,
)

FORMULARIO = ARQUIVOS_DA_LEITURA | ARQUIVOS_DA_SEGUNDA_LEITURA
TABELA_DO_ARQUIVO = {nome: nome for nome in FORMULARIO} | {"plantao": "plantoes"}
TABELAS_DO_BRUTO: dict[str, type[BaseModel]] = {
    TABELA_DO_ARQUIVO[nome]: modelo for nome, modelo in FORMULARIO.items()} | TABELAS_DO_PIPELINE
# campo novo do modelo entra mesmo assim: os modelos mandam na tabela (dlt_config, em modelos_da_leitura.py)
MODO_DE_CARGA = {
    "write_disposition": {"disposition": "merge", "strategy": "delete-insert"},
    "merge_key": "chave_plantao",
    "schema_contract": {"tables": "evolve", "columns": "freeze", "data_type": "freeze"},
}


def tabela_do_bruto(nome: str, linhas: list[dict]) -> DltResource:
    """Uma tabela de `bruto`, validada pelo modelo dela antes de carregar; sem linhas, só cria a tabela."""
    def linhas_ou_tabela_vazia():
        yield linhas or dlt.mark.materialize_table_schema()
    return dlt.resource(linhas_ou_tabela_vazia, name=nome, columns=TABELAS_DO_BRUTO[nome], **MODO_DE_CARGA)


def criar_tabelas(pipeline: dlt.Pipeline) -> None:
    pipeline.run([tabela_do_bruto(nome, []) for nome in TABELAS_DO_BRUTO])


def carregar(pipeline: dlt.Pipeline, leitura: LeituraConferida, pasta_do_plantao: Path, pasta_de_saida: Path) -> None:
    if leitura.erros:
        raise LeituraComErros("\n".join(leitura.erros))
    linhas = {TABELA_DO_ARQUIVO[nome]: [linha.model_dump() for linha in lidas]
              for nome, lidas in leitura.linhas.items()}
    listagem = [recurso.apply_hints(**MODO_DE_CARGA) for recurso in (
        arquivos_de_entrada(pasta_do_plantao), arquivos_na_pasta_de_saida(pasta_de_saida),
        textos_dos_laudos(pasta_do_plantao))]
    recursos = {nome: tabela_do_bruto(nome, linhas.get(nome, [])) for nome in TABELAS_DO_BRUTO}
    recursos |= {recurso.name: recurso for recurso in listagem}
    pipeline.run([recurso.add_map(lambda linha: linha | {"chave_plantao": leitura.chave_plantao})
                  for recurso in recursos.values()])
