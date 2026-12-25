# -*- coding: utf-8 -*-
"""A interface do motor é gerador/motor/__init__.py: fora de gerador/motor/, o gerador só conhece `import motor`.
Rodar: python3 -m unittest discover -s tests"""
import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA_DO_MOTOR = RAIZ / "gerador" / "motor"
INTERFACE = PASTA_DO_MOTOR / "__init__.py"
PARTES = {p.stem for p in PASTA_DO_MOTOR.glob("*.py")} - {"__init__"}
CAMINHO = re.compile(r"(^|/)motor(/|$)|\bevolucao\.py")  # RAIZ / "gerador" / "motor", "gerador/motor/evolucao.py"
EXEMPLO = RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json"
TEM_PDF = bool(shutil.which("soffice") and shutil.which("pdfinfo") and shutil.which("pdftoppm"))


def _docstrings(arvore):
    """Os textos de documentação: podem apontar o evolucao.py como o motor."""
    return {id(n.value) for n in ast.walk(arvore) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}


def _corrente(no):
    """motor.peso._num -> ["motor", "peso", "_num"]; o que não é nome com pontos -> []."""
    nomes = []
    while isinstance(no, ast.Attribute):
        nomes.insert(0, no.attr)
        no = no.value
    return [no.id] + nomes if isinstance(no, ast.Name) else []


def _parte(nome):
    """O nome é do motor ou de um módulo dele (peso.py aparece também como PESO)?"""
    return nome == "motor" or nome.lower() in PARTES


def _apelidos(arvore, do_motor):
    """do_motor mais os nomes que recebem um módulo do motor por atribuição simples (P = motor.peso; Q = P)."""
    trocas = [(a.id, _corrente(no.value)) for no in ast.walk(arvore) if isinstance(no, ast.Assign)
              for a in no.targets if isinstance(a, ast.Name)]
    while True:
        novos = {a for a, nomes in trocas if nomes and (nomes[-1] in do_motor or _parte(nomes[-1]) and nomes[1:])}
        if novos <= do_motor:
            return do_motor
        do_motor = do_motor | novos


def _modulos_publicos():
    """Os módulos que a interface oferece: from motor import peso vale; from motor import checagens, não."""
    return {a.name for no in ast.walk(ast.parse(INTERFACE.read_text(encoding="utf-8"))) if isinstance(no, ast.Import)
            for a in no.names if a.name in PARTES}


def faltas(codigo):
    """O que um arquivo sabe do motor sem passar pela interface: caminho, arquivo interno ou nome privado."""
    arvore = ast.parse(codigo)
    docs, do_motor, achados = _docstrings(arvore), {"motor"}, []
    internos = PARTES - _modulos_publicos()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            achados += [f"linha {no.lineno}: importa {a.name}" for a in no.names
                        if a.name.split(".")[0] in PARTES or a.name.startswith("motor.")]
            do_motor |= {a.asname for a in no.names if a.name == "motor" and a.asname}
        elif isinstance(no, ast.ImportFrom):
            if no.module in PARTES or (no.module or "").startswith("motor."):
                achados.append(f"linha {no.lineno}: importa {no.module}")
            elif no.module == "motor":
                do_motor |= {a.asname or a.name for a in no.names}
                achados += [f"linha {no.lineno}: nome privado {a.name}" for a in no.names if a.name.startswith("_")]
                achados += [f"linha {no.lineno}: importa {a.name}" for a in no.names if a.name in internos]
            else:  # o motor visto por outro arquivo: from labs_72h import labs
                do_motor |= {a.asname or a.name for a in no.names if _parte(a.name)}
        elif isinstance(no, ast.Constant) and isinstance(no.value, str) and id(no) not in docs:
            if CAMINHO.search(no.value):
                achados.append(f"linha {no.lineno}: caminho do motor")
    do_motor = _apelidos(arvore, do_motor)
    for no in ast.walk(arvore):
        nomes = _corrente(no)
        if nomes and nomes[-1].startswith("_") and (do_motor & set(nomes[:-1]) or any(map(_parte, nomes[1:-1]))):
            achados.append(f"linha {no.lineno}: nome privado {'.'.join(nomes)}")
    return achados


class SoAInterfaceConheceOMotor(unittest.TestCase):
    def test_gerador_so_usa_a_interface(self):
        arquivos = sorted(p for p in (RAIZ / "gerador").rglob("*.py") if PASTA_DO_MOTOR not in p.parents)
        self.assertIn(RAIZ / "gerador" / "gerar_docx.py", arquivos)
        achados = {str(p.relative_to(RAIZ)): faltas(p.read_text(encoding="utf-8")) for p in arquivos}
        self.assertEqual({p: f for p, f in achados.items() if f}, {}, "use o motor por import motor")

    def test_o_motor_inteiro_mora_em_gerador_motor(self):
        self.assertLessEqual({"evolucao", "fixos", "bic", "labs", "peso", "checagens"}, PARTES)
        self.assertEqual(list((RAIZ / "skills" / "gravar-no-banco-sasi").rglob("*.py")), [])

    def test_a_interface_reexporta_os_nomes_do_motor(self):
        nomes = ("bic fixos labs peso AGREGADO ORDEM_VITAIS build chaves_fora_de_hora classify compactar compute_leito "
                 "ler_data por_hora preparar").split()
        r = subprocess.run([sys.executable, "-B", "-c", "import motor, sys; print(motor.__file__); "
                            "print([n for n in sys.argv[1:] if not hasattr(motor, n)])", *nomes],
                           cwd=RAIZ / "gerador", capture_output=True, text=True)
        self.assertEqual(r.stdout.splitlines(), [str(INTERFACE), "[]"], r.stderr)

    def test_o_teste_acusa_cada_jeito_de_passar_por_fora(self):
        for codigo in ('sys.path.insert(0, str(RAIZ / "gerador" / "motor"))',
                       'rodar("gerador/motor/evolucao.py")', "import evolucao as motor", "import motor.peso",
                       "from motor.bic import fmt", "from motor import checagens",
                       "def f():\n    import peso", "from bic import fmt",
                       "import motor\nmotor._fmt(1)", "import motor as m\nm.peso._num(1)",
                       "from motor import peso as PESO\nPESO._num(1)", "from motor import _fmt",
                       "import gerar_docx\ngerar_docx.motor._fmt(1)", "import validar\nvalidar.bic._num(1)",
                       "import validar\nvalidar.PESO._num(1)", "from labs_72h import labs\nlabs._x(1)",
                       "from validar import motor as m\nm._fmt(1)", "import motor\nP = motor.peso\nP._num(1)",
                       "import motor\ndef f():\n    return Q._num(1)\nP = motor.peso\nQ = P"):
            with self.subTest(codigo):
                self.assertEqual(len(faltas(codigo)), 1, faltas(codigo))

    def test_o_teste_deixa_passar_o_uso_pela_interface(self):
        self.assertEqual(faltas('"""A conta é do evolucao.py."""\nimport motor\nfrom motor import labs\n'
                                'motor.ler_data("01/01/2026")\nmotor.fixos.uso({}, "")\nlabs.extrair("")\n'
                                'self._data = 1\n'), [])


class ComandosDeOutraPasta(unittest.TestCase):
    """Os comandos do plantão rodam pelo caminho do arquivo, com a pasta atual em qualquer lugar."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fora = Path(tmp.name)
        self.plantao = json.loads(EXEMPLO.read_text(encoding="utf-8"))

    def rodar(self, comando, *argumentos):
        return subprocess.run([sys.executable, "-B", str(RAIZ / "gerador" / comando), *argumentos], cwd=self.fora,
                              capture_output=True, text=True)

    def gravar(self, nome, dados):
        (self.fora / nome).write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        return nome

    def test_validar(self):
        r = self.rodar("validar.py", self.gravar("plantao.json", self.plantao))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Validação: OK", r.stdout)
        self.plantao["meta"]["data"] = "01/01"
        self.assertEqual(self.rodar("validar.py", self.gravar("sem-ano.json", self.plantao)).returncode, 2)

    def test_gerar_docx(self):
        r = self.rodar("gerar_docx.py", self.gravar("plantao.json", self.plantao), "--saida", "saida", "--sem-ajuste")
        self.assertEqual(r.returncode, 0 if TEM_PDF else 4, r.stdout + r.stderr)
        self.assertTrue((self.fora / "saida" / "01-01-26-uti2-ficha-cola-diurno.docx").exists())
        del self.plantao["leitos"][0]["ficha"]
        r = self.rodar("gerar_docx.py", self.gravar("sem-ficha.json", self.plantao), "--saida", "outra")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    @unittest.skipUnless(TEM_PDF, "sem LibreOffice/poppler")
    def test_ficha_cola_sozinha(self):
        r = self.rodar("ficha_cola.py", self.gravar("plantao.json", self.plantao), "ficha.docx")
        self.assertEqual((r.returncode, r.stdout), (0, "ficha.docx\n"), r.stderr)
        self.assertTrue((self.fora / "ficha.docx").exists())

    def test_demo_do_motor(self):
        r = self.rodar("motor/evolucao.py", "--demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Sinais vitais + balanço", r.stdout)

    def test_serie_de_72_h(self):
        painel = {"pacientes": [{"leito": "09", "nome": "PACIENTE FICTICIO", "valores": [
            ["2030-01-10T12:00:00.000Z", "K", "4,1", "POTASSIO"]]}]}
        r = self.rodar("labs_72h.py", "--valores", self.gravar("painel.json", painel), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["09"]["lab"], ["K 4,1"])
        self.assertEqual(self.rodar("labs_72h.py").returncode, 2)  # sem laudo nem painel


if __name__ == "__main__":
    unittest.main()
