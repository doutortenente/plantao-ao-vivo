"""Fixtures dos testes que usam os plantões reais. Eles ficam fora do git, na pasta da variável PLANTOES_REAIS."""

import os
from pathlib import Path

import pytest
from plantoes_reais.diferencas_explicadas import Toleradas

TOLERADAS = pytest.StashKey[Toleradas]()
TURNOS_REAIS = ("19-12-26-uti2-not/noturno-19-12", "19-12-26-uti2-not/diurno-20-12")


@pytest.fixture(scope="session")
def pasta_dos_plantoes_reais() -> Path:
    pasta = os.environ.get("PLANTOES_REAIS")
    if not pasta or not Path(pasta).is_dir():
        pytest.skip("PLANTOES_REAIS não aponta para a pasta dos plantões reais")
    return Path(pasta)


@pytest.fixture(params=TURNOS_REAIS, ids=lambda turno: turno.rsplit("/", 1)[-1])
def turno_real(request: pytest.FixtureRequest, pasta_dos_plantoes_reais: Path) -> Path:
    """Pasta de um turno real: plantao.json e referencia-gerador-antigo/."""
    turno = pasta_dos_plantoes_reais / request.param
    if not (turno / "plantao.json").is_file():
        pytest.skip(f"o turno {request.param} ainda não tem plantao.json")
    return turno


@pytest.fixture(scope="session")
def toleradas(request: pytest.FixtureRequest) -> Toleradas:
    return request.config.stash.setdefault(TOLERADAS, Toleradas())


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter, config: pytest.Config) -> None:
    """No fim, quantas diferenças contra o entregue foram toleradas, por leito e por tipo."""
    if resumo := list(config.stash.get(TOLERADAS, Toleradas()).resumo()):
        terminalreporter.section("diferenças explicadas contra o entregue")
        for linha in resumo:
            terminalreporter.write_line(linha)
