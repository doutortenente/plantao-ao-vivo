"""Fixtures do pytest: a pasta dos plantões reais e uma rodada do pipeline por plantão, sempre no banco local."""
import os
from collections.abc import Callable
from functools import cache
from pathlib import Path

import pytest

PLANTOES = ("15-12-26-uti2-not", "19-12-26-uti2-not", "19-12-26-uti2-not/20-12-26-uti2-diurno")


@pytest.fixture(scope="session")
def pasta_dos_plantoes() -> Path:
    pasta = Path(os.environ.get("PASTA_DOS_PLANTOES") or os.devnull)
    if not all((pasta / plantao / "leitura").is_dir() for plantao in PLANTOES):
        pytest.fail("defina PASTA_DOS_PLANTOES com 15-12-26-uti2-not, 19-12-26-uti2-not e "
                    "19-12-26-uti2-not/20-12-26-uti2-diurno (inputs, outputs, leitura); baixe pelo conector, "
                    "ver skills/trocar-arquivos-com-onedrive", pytrace=False)
    return pasta


@pytest.fixture(scope="session")
def rodar_plantao(pasta_dos_plantoes: Path, tmp_path_factory: pytest.TempPathFactory) -> Callable:
    """`rodar_plantao(um dos PLANTOES)` gera os documentos na primeira chamada e devolve o mesmo resultado nas outras."""
    @cache
    def rodar(plantao: str):
        from pipeline_do_plantao.comandos import gerar_documentos  # aqui, para a coleta não depender do pipeline
        pasta = tmp_path_factory.mktemp(Path(plantao).name)
        with pytest.MonkeyPatch.context() as ambiente:  # só nesta geração: o teste que chama pode ter o banco dele
            ambiente.setenv("ALVO_DO_BANCO", "local")
            ambiente.setenv("ARQUIVO_DO_BANCO", str(pasta / "banco.duckdb"))
            ambiente.delenv("MOTHERDUCK_TOKEN", raising=False)
            return gerar_documentos(pasta_dos_plantoes / plantao, pasta / "saida")

    return rodar
