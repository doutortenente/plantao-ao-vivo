"""Depois da entrega: guarda o plantão no banco (plantao_ao_vivo/banco), para o próximo plantão consultar.

Valida antes, faz a conta de novo e guarda o JSON de cada leito, o texto da evolução e os exames que estão na pasta
do plantão. Não faz parte do `kedro run` sem nome: só guarda quando é chamado. Rodar de novo troca o que havia
daquele plantão."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos
from plantao_ao_vivo.pipelines.validar import create_pipeline as validar


def create_pipeline(**kwargs) -> Pipeline:
    return validar() + Pipeline([
        node(nos.texto_para_guardar, inputs=["plantao", "avisos_validacao"], outputs="texto", name="calcular"),
        node(nos.guardar, inputs=["plantao", "texto", "params:pasta", "params:banco"], outputs=None,
             name="guardar"),
    ])
