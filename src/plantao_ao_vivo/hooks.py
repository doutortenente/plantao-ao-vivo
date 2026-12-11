"""Gancho do Kedro: antes de rodar, o arquivo do plantão tem de existir e ser JSON.

Sem isto, um `plantao.json` que falta ou está quebrado virava uma pilha de erro do Kedro. Aqui ele vira a
mesma frase (e o mesmo código de saída 2) do comando de sempre.
"""
from pathlib import Path

from kedro.framework.hooks import hook_impl

from plantao_ao_vivo import etapas
from plantao_ao_vivo.pipelines.nos import Falha

PLANTAO = "plantao"  # o nome do JSON do plantão no conf/base/catalog.yml (<pasta>/plantao.json)


class ArquivoDoPlantao:
    @hook_impl
    def before_pipeline_run(self, pipeline, catalog):
        if PLANTAO not in pipeline.inputs():
            return  # o `preparar` roda antes de o JSON existir
        try:
            etapas.ler(Path(catalog.load("params:pasta")) / "plantao.json")
        except etapas.Parou as parou:
            raise Falha(parou) from None
