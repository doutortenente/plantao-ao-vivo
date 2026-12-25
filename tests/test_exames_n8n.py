"""Roda os testes em JavaScript do leitor de laudo do n8n (tests/exames_n8n.test.js) dentro do unittest do CI."""
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("node"), "node não instalado")
class TestExamesN8n(unittest.TestCase):
    def test_leitor_e_resposta(self):
        r = subprocess.run(["node", "--test", str(RAIZ / "tests" / "exames_n8n.test.js")],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])


class PassoDoCI(unittest.TestCase):
    def test_o_ci_roda_os_testes_em_javascript_depois_dos_python(self):
        passos = (RAIZ / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8").split("- name: ")
        python = next(i for i, p in enumerate(passos) if "python -m unittest discover -s tests" in p)
        depois = [p for p in passos[python + 1:] if "run: node --test " in p]
        self.assertEqual(len(depois), 1, passos)
        for arq in sorted((RAIZ / "tests").glob("*.test.js")):
            self.assertIn(f"tests/{arq.name}", depois[0])


if __name__ == "__main__":
    unittest.main()
