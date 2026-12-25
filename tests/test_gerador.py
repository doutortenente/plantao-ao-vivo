# -*- coding: utf-8 -*-
"""Testes do gerador (entrada e saída do gerar_docx.py). Rodar: python3 -m unittest discover -s tests"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EXEMPLO = RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json"
sys.path.insert(0, str(RAIZ / "gerador"))
import gerar_docx  # noqa: E402
import motor  # noqa: E402

from docx import Document  # noqa: E402


def rodar(plantao, *extra):
    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "plantao.json"
        js.write_text(json.dumps(plantao, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(RAIZ / "gerador" / "gerar_docx.py"), str(js),
                            "--saida", str(Path(tmp) / "saida"), *extra], capture_output=True, text=True)
        saidas = sorted(p.name for p in (Path(tmp) / "saida").glob("*")) if (Path(tmp) / "saida").exists() else []
        return r, saidas


class FichaObrigatoria(unittest.TestCase):
    def test_leito_sem_ficha_para_com_erro(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        del dados["leitos"][0]["ficha"]
        r, saidas = rodar(dados, "--sem-ajuste")
        self.assertEqual(r.returncode, 2)
        self.assertIn("leito(s) 99 sem o bloco `ficha`", r.stderr)
        self.assertEqual(saidas, [])  # nada sai no modelo rejeitado

    def test_sem_ajuste_gera_os_dois(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        r, saidas = rodar(dados, "--sem-ajuste")
        # sem LibreOffice os Word saem, mas a conferência não deixa entregar (sem PDF, sem contar folhas)
        tem_pdf = shutil.which("soffice") and shutil.which("pdfinfo")
        self.assertEqual(r.returncode, 0 if tem_pdf else 4, r.stdout + r.stderr)
        self.assertIn("01-01-26-uti2-evolucoes-diurno.docx", saidas)
        self.assertIn("01-01-26-uti2-ficha-cola-diurno.docx", saidas)


class EvolucaoNoWord(unittest.TestCase):
    """O Word traz o texto do motor, parágrafo a parágrafo; o subitem "=>" vira recuo."""

    def setUp(self):
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        dados["leitos"][0].update(
            problemas=["Choque séptico de foco pulmonar", "=> Pneumonia comunitária grave", "HAS"],
            historia=["HMA: Febre; avaliado às 10:30 no pronto-socorro.", "Chegou às 11:15 na UTI."],
            dispositivos=[{"nome": "IOT"}, {"nome": "SVD", "inicio": "30/12/25"}],
            uso={"dva": ["Noradrenalina"], "sedacao": [], "antibioticos": [], "npt": False, "tne": True,
                 "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"}]},
            exames_complementares=["- RX de tórax (30/12/25): consolidação em base direita."],
            conduta=["1. Infeccioso:", "- Colher hemoculturas;", "=> Se febre: escalonar."])
        self.dados = dados
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "evo.docx"
            gerar_docx.gerar_evolucoes(dados, caminho)
            self.pars = Document(str(caminho)).paragraphs

    def paragrafo(self, comeco):
        return next(p for p in self.pars if p.text.startswith(comeco))

    def test_cabecalho_e_abertura(self):
        self.assertEqual([p.text for p in self.pars[:4]],
                         ["99 - PACIENTE FICTÍCIO DE EXEMPLO", "EVOLUÇÃO DIURNA UTI 2 01/01/26",
                          "Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:",
                          "1. Choque séptico de foco pulmonar"])

    def test_o_mesmo_texto_do_motor(self):
        texto, _ = motor.build(self.dados)
        self.assertEqual([p.text for p in self.pars if p.text], [l.strip() for l in texto.splitlines() if l.strip()])

    def test_subitem_com_recuo_de_paragrafo(self):
        for comeco in ("=> Pneumonia", "=> Prévios", "=> Se febre"):
            with self.subTest(comeco):
                pf = self.paragrafo(comeco).paragraph_format
                acima = self.pars[[p.text for p in self.pars].index(self.paragrafo(comeco).text) - 1].paragraph_format
                inicio = pf.left_indent + pf.first_line_indent
                self.assertGreater(inicio, (acima.left_indent or 0) + (acima.first_line_indent or 0))

    def test_rotulos_em_negrito_e_a_hora_nao_e_rotulo(self):
        def negrito(comeco):
            return "".join(r.text for r in self.paragrafo(comeco).runs if r.bold)
        self.assertEqual(negrito("HMA:"), "HMA:")
        self.assertEqual(negrito("Chegou às"), "")  # "Chegou às 11:" não é rótulo
        self.assertEqual(negrito("Peso:"), "Peso:Altura:")
        self.assertEqual(negrito("Drogas Vasoativas"), "Drogas Vasoativas:")
        self.assertEqual(negrito("Uso:"), "Uso:")
        self.assertEqual(negrito("Paciente de"), "")
        self.assertEqual(negrito("PAS:"), "PAS:[1x < 90]")  # o bloco de vitais não depende da posição


class CabecalhoFonteUnica(unittest.TestCase):
    def test_ficha_usa_alergia_dx_e_disp_do_leito(self):
        sys.path.insert(0, str(RAIZ / "gerador"))
        import ficha_cola
        from docx import Document
        dados = json.loads(EXEMPLO.read_text(encoding="utf-8"))
        self.assertNotIn("alergia", dados["leitos"][0]["ficha"])
        with tempfile.TemporaryDirectory() as tmp:
            cola = Path(tmp) / "cola.docx"
            ficha_cola.gerar(dados, cola, {})
            texto = "\n".join(p.text for p in Document(str(cola)).element.body.iter()
                              if hasattr(p, "text") and p.text)
        self.assertIn("DIPIRONA", texto)
        self.assertIn("LRA KDIGO I", texto)
        self.assertIn("CVC VJID 01/01", texto)
        self.assertIn("CONTROLES  01/01  ·  07 - 05 h", texto)


if __name__ == "__main__":
    unittest.main()
