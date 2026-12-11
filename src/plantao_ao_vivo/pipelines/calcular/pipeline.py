"""Etapa da conta: do JSON do plantão ao texto das evoluções e aos avisos do rodapé."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.motor import build_passagem as motor


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline([
        node(motor.build, inputs="plantao", outputs=["evolucoes_txt", "avisos_motor"], name="calcular"),
    ])
