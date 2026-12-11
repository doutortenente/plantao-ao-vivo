"""Registro dos pipelines: os comandos do plantão, pelo nome que vai em `kedro run --pipelines=<nome>`.

Sem dizer qual, o `kedro run` faz o `gerar`: do JSON do plantão à entrega.

A lista é escrita à mão (e não achada pelo `find_pipelines` do Kedro) porque o Kedro, quando recebe
`--pipelines=<nome>`, só carrega o pipeline pedido, e o padrão aqui aponta para um deles.
"""
from __future__ import annotations

from kedro.pipeline import Pipeline

from plantao_ao_vivo.pipelines import calcular, exames, gerar, guardar, preparar, sasi, validar

COMANDOS = {"preparar": preparar, "exames": exames, "validar": validar, "calcular": calcular, "gerar": gerar,
            "guardar": guardar, "sasi": sasi}
PADRAO = "gerar"


def register_pipelines() -> dict[str, Pipeline]:
    pipelines = {nome: modulo.create_pipeline() for nome, modulo in COMANDOS.items()}
    pipelines["__default__"] = pipelines[PADRAO]
    return pipelines
