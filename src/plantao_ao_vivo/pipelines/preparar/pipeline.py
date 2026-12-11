"""Antes da leitura: arruma o material que chegou (inventário, recortes, laudos em texto, evolução anterior)."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline([
        node(nos.preparar, inputs=["params:pasta", "params:entrada"], outputs=None, name="preparar"),
    ])
