# -*- coding: utf-8 -*-
"""Os comandos do Kedro (`uv run kedro run ...`) têm de dar o mesmo resultado que o código que eles ligam.
Rodar: uv run pytest"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from plantao_ao_vivo.motor import build_passagem as motor

RAIZ = Path(__file__).resolve().parents[1]
EXEMPLO = RAIZ / "data" / "exemplo" / "plantao.json"


def kedro(pasta, *args):
    """Roda `kedro run` como o operador roda, apontando para a pasta do plantão."""
    return subprocess.run([sys.executable, "-m", "kedro", "run", f"--params=pasta={pasta}", *args], cwd=RAIZ,
                          capture_output=True, text=True, timeout=600)


class Calcular(unittest.TestCase):
    def test_texto_e_avisos_iguais_aos_do_motor(self):
        texto, avisos = motor.build(json.loads(EXEMPLO.read_text(encoding="utf-8")))
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(EXEMPLO, Path(tmp) / "plantao.json")
            r = kedro(tmp, "--pipelines=calcular")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((Path(tmp) / "saida" / "evolucoes.txt").read_text(encoding="utf-8"), texto)
            self.assertEqual(json.loads((Path(tmp) / "saida" / "avisos.json").read_text(encoding="utf-8")), avisos)

    def test_sem_o_json_do_plantao_para_com_erro(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = kedro(tmp, "--pipelines=calcular")
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
