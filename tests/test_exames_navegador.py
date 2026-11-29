"""Roda os testes em JavaScript do leitor de exames no navegador (tests/exames_navegador.test.js) no unittest do CI."""
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("node"), "node não instalado")
class TestExamesNavegador(unittest.TestCase):
    def test_leitor_no_navegador(self):
        r = subprocess.run(["node", "--test", str(RAIZ / "tests" / "exames_navegador.test.js")],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
