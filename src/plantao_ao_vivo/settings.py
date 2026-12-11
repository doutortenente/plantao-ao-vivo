"""Configuração do projeto no Kedro. Só o que foge do padrão está aqui.

A configuração mora em `conf/`: `conf/base` vai para o repositório e `conf/local`
fica só na máquina (é onde entra o que não pode ser versionado).
"""

from plantao_ao_vivo.hooks import ArquivoDoPlantao

HOOKS = (ArquivoDoPlantao(),)

CONFIG_LOADER_ARGS = {
    "base_env": "base",
    "default_run_env": "local",
}
