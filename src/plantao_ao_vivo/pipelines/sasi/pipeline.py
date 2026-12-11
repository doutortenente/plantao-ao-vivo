"""Só quando ele pede o SASI: escreve em <pasta>/sasi os números do plantão com os nomes de campo do SASI.

Valida antes e põe num arquivo por leito o que o motor contou (plantao_ao_vivo/entrega/sasi.py). Não grava no
Supabase: a gravação segue sendo do deploy (.claude/skills/sasi-ingest-export). Não faz parte do `kedro run` sem
nome."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos
from plantao_ao_vivo.pipelines.validar import create_pipeline as validar


def create_pipeline(**kwargs) -> Pipeline:
    return validar() + Pipeline([
        node(nos.sasi, inputs=["plantao_pronto", "params:pasta"], outputs=None, name="sasi"),
    ])
