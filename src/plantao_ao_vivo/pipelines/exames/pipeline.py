"""Antes da leitura: busca no Banco de Resultados os exames de cada leito, sem navegador.

Grava na pasta do plantão as linhas do Laboratório (labs-site.json e labs-site.txt) e a série de 72 h da ficha-cola
(labs72.json). Quem buscar vem do labs-pedido.json ou, sem ele, dos leitos do plantao.json. O usuário e a senha do
site ficam no ambiente (RESULTADOS_USUARIO e RESULTADOS_SENHA). Não faz parte do `kedro run` sem nome."""
from kedro.pipeline import Pipeline, node

from plantao_ao_vivo.pipelines import nos


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline([
        node(nos.exames, inputs=["params:pasta"], outputs=None, name="exames"),
    ])
