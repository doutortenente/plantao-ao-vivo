"""Antes da leitura: arruma o material que chegou (inventário, recortes, laudos em texto, evolução anterior).

Leito que veio sem arquivo de evolução ganha a do último plantão guardado no banco (comando guardar)."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline([
        node(nos.preparar, inputs=["params:pasta", "params:entrada"], outputs="manifest", name="preparar"),
        node(nos.evolucao_do_banco, inputs=["manifest", "params:pasta", "params:banco", "params:unidade"],
             outputs=None, name="evolucao_do_banco"),
    ])
