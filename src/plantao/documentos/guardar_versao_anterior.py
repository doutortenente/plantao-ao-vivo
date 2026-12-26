"""A versão anterior de um documento refeito: o Word não tem histórico, e refazer não pode apagar a que já saiu."""

import shutil
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path


def guardar_versao_anterior(pasta: Path, nomes: Sequence[str]) -> Path | None:
    """Move os arquivos que seriam sobrescritos para historico/<data-hora>/. Devolve essa pasta, ou None."""
    anteriores = [pasta / nome for nome in nomes if (pasta / nome).exists()]
    if not anteriores:
        return None
    historico = pasta / "historico" / f"{datetime.now():%Y-%m-%d_%H%M%S-%f}"
    historico.mkdir(parents=True)
    for arquivo in anteriores:
        shutil.move(arquivo, historico / arquivo.name)
    return historico
