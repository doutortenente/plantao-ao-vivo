"""Depois da leitura, do JSON à entrega: valida, gera os Word e o PDF, faz a conta, confere e monta a entrega.

É a mesma sequência do `python -m plantao_ao_vivo.gerador.gerar_docx`, etapa por etapa (plantao_ao_vivo/etapas.py).
Saída diferente de 0 = não entregar."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos
from plantao_ao_vivo.pipelines.validar import create_pipeline as validar


def create_pipeline(**kwargs) -> Pipeline:
    return validar() + Pipeline([
        node(nos.gerar, inputs=["plantao_pronto", "params:pasta", "params:sem_ajuste"], outputs="gerado",
             name="gerar"),
        node(nos.calcular_para_entregar, inputs=["plantao", "avisos_validacao"], outputs=["texto", "avisos"],
             name="calcular"),
        node(nos.conferir, inputs=["plantao_pronto", "gerado", "params:sem_ajuste"], outputs="conferido",
             name="conferir"),
        node(nos.entregar, inputs=["plantao_pronto", "texto", "avisos", "gerado", "conferido"], outputs=None,
             name="entregar"),
    ])
