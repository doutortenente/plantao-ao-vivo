"""Confere o JSON do plantão (contrato e regras clínicas), sem gerar nada."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline([
        node(nos.validar, inputs="plantao", outputs=["plantao_pronto", "avisos_validacao"], name="validar"),
    ])
