"""Roda os testes em JavaScript de exames-laboratorio/ junto com os do Python."""

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).parents[1]


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm não instalado")
def test_leitor_de_laudos_em_javascript():
    comando = ["npm", "test", "--prefix", "exames-laboratorio"]
    rodada = subprocess.run(comando, cwd=RAIZ, capture_output=True, text=True, timeout=120)
    assert rodada.returncode == 0, rodada.stdout[-4000:] + rodada.stderr[-2000:]
