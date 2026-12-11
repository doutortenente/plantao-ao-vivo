"""Só a conta: a prévia do texto das evoluções e dos avisos do rodapé, sem Word.

A prévia fica em <pasta>/previa, fora de <pasta>/saida: o que está em saida é a última versão gerada, e é contra
ela que a próxima geração diz o que mudou."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline([
        node(nos.calcular, inputs="plantao", outputs=["previa_evolucoes", "previa_avisos"], name="calcular"),
    ])
