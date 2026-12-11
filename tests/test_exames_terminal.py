"""Roda os testes em JavaScript do comando exames (tests/exames_terminal.test.js) no unittest do CI: a entrada no
site, a busca e a leitura dos laudos contra um site de mentira (tests/fixtures/site_ficticio.js), com o pdf.js de verdade."""
import os
import shutil
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PRONTO = bool(shutil.which("node")) and (RAIZ / "n8n" / "exames" / "node_modules" / "pdfjs-dist" / "package.json").exists()
# No CI não se pula: se o Node ou o leitor de PDF faltar lá, o teste falha e avisa.
EXIGIDO = PRONTO or bool(os.environ.get("CI"))
MOTIVO = "falta o Node ou o leitor de PDF (bash scripts/preparar_nuvem.sh --aqui instala)"


@unittest.skipUnless(EXIGIDO, MOTIVO)
class TestExamesTerminal(unittest.TestCase):
    def test_terminal_contra_o_site_de_mentira(self):
        r = subprocess.run(["node", "--test", str(RAIZ / "tests" / "exames_terminal.test.js")],
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-6000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
