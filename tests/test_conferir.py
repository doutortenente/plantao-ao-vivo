# -*- coding: utf-8 -*-
"""Testes do gerador/conferir.py. Rodar: python3 -m unittest discover -s tests"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import conferir as C  # noqa: E402
import estilo as E  # noqa: E402

from docx import Document  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Pt, RGBColor  # noqa: E402

TEM_PDF = bool(shutil.which("soffice") and shutil.which("pdfinfo"))


def docx_com(tmp, linhas, fonte=E.FONTE, tam=E.CORPO, cor=None, fundo=None):
    doc = Document()
    doc.styles["Normal"].font.name = E.FONTE
    for txt in linhas:
        p = doc.add_paragraph()
        r = p.add_run(txt)
        r.font.name = fonte; r.font.size = Pt(tam)
        if cor:
            r.font.color.rgb = RGBColor(0xC0, 0, 0)
        if fundo:
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fundo)
            p._p.get_or_add_pPr().append(shd)
    caminho = Path(tmp) / "x.docx"
    doc.save(caminho)
    return caminho


class Docx(unittest.TestCase):
    def test_limpo_passa(self):
        with tempfile.TemporaryDirectory() as tmp:
            erros, avisos = C.conferir_docx(docx_com(tmp, ["PAS: 132 - 88 mmHg [1x < 90]", "– RX tórax"]),
                                            C.TAM_FICHA)
        self.assertEqual(erros, [])

    def test_pega_revisar_travessao_seta(self):
        with tempfile.TemporaryDirectory() as tmp:
            erros, _ = C.conferir_docx(docx_com(tmp, ["PAS: 132 (revisar) - 88", "FC: 112 – 88 bpm",
                                                      "1. IRA ↑ CR 1,7"]), C.TAM_EVOLUCAO, evolucao=True)
        txt = "\n".join(erros)
        self.assertIn("(revisar)", txt)
        self.assertIn("travessão", txt)
        self.assertIn("seta", txt)

    def test_pega_nota_de_leitura_na_evolucao(self):  # 05/12/2026
        linhas = ["Sup O2: CNAF FiO2 40 % (FiO2 das 07 h rasurada)", "PAD: 75 - 61 mmHg (17 h ilegível)",
                  "Evacuação: não registrada"]
        with tempfile.TemporaryDirectory() as tmp:
            erros, _ = C.conferir_docx(docx_com(tmp, linhas), C.TAM_EVOLUCAO, evolucao=True)
        self.assertEqual(sum("nota de leitura" in e for e in erros), 3, erros)

    def test_pega_cor_fonte_tamanho(self):
        with tempfile.TemporaryDirectory() as tmp:
            erros, _ = C.conferir_docx(docx_com(tmp, ["K 3,3"], fonte="Arial", tam=12, cor=True), C.TAM_EVOLUCAO)
        txt = "\n".join(erros)
        self.assertIn("Arial", txt)
        self.assertIn("12 pt", txt)
        self.assertIn("cor", txt)

    def test_excecoes_aprovadas_na_ficha(self):
        for t in (8, 9, 13, 20, 9.5, 8.5):
            self.assertIn(t, C.TAM_FICHA)
        self.assertNotIn(13, C.TAM_EVOLUCAO)

    def test_sem_grade_de_controles_sem_corpo_mais_um(self):  # o corpo + 1 era só das células da grade
        for t in (11, 10.5):
            self.assertNotIn(t, C.TAM_FICHA)

    def test_fundo_cinza_passa(self):
        with tempfile.TemporaryDirectory() as tmp:
            erros, _ = C.conferir_docx(docx_com(tmp, ["PRESCRIÇÃO"], fundo=E.PAPEL_CINZA_FAIXA), C.TAM_FICHA)
        self.assertEqual(erros, [])

    def test_fundo_colorido_e_erro(self):
        with tempfile.TemporaryDirectory() as tmp:
            erros, _ = C.conferir_docx(docx_com(tmp, ["PRESCRIÇÃO"], fundo="FFFF00"), C.TAM_FICHA)
        self.assertTrue(any("fundo" in e for e in erros), erros)


@unittest.skipUnless(TEM_PDF, "sem LibreOffice/pdfinfo")
class Paginas(unittest.TestCase):
    def test_conta_folhas_por_leito(self):
        sys.path.insert(0, str(RAIZ / "gerador"))
        import gerar_docx
        import ficha_cola
        dados = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            evo, cola = Path(tmp) / "evo.docx", Path(tmp) / "cola.docx"
            gerar_docx.gerar_evolucoes(dados, evo)
            ficha_cola.gerar(dados, cola, {})
            erros, _, pngs = C.conferir(evo, cola, 1)
            self.assertEqual(erros, [])
            self.assertTrue(pngs)
            self.assertFalse(evo.with_suffix(".pdf").exists())  # a evolução se entrega só em Word
            self.assertTrue((Path(tmp) / "paginas" / "evo.pdf").exists())
            erros, _, _ = C.conferir(evo, cola, 2)
            self.assertTrue(any("1 folha por leito" in e for e in erros))

    def test_pdf_mais_velho_que_o_docx_e_refeito(self):
        sys.path.insert(0, str(RAIZ / "gerador"))
        import gerar_docx
        import ficha_cola
        dados = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            evo, cola = Path(tmp) / "evo.docx", Path(tmp) / "cola.docx"
            gerar_docx.gerar_evolucoes(dados, evo)
            ficha_cola.gerar({"meta": dados["meta"], "leitos": dados["leitos"] * 2}, cola, {})
            pdf = cola.with_suffix(".pdf")
            ficha_cola.gerar(dados, Path(tmp) / "um.docx", {})
            pdf.write_bytes(C.para_pdf(Path(tmp) / "um.docx").read_bytes())  # PDF de 1 folha, de outra versão
            os.utime(pdf, (time.time() - 3600,) * 2)
            erros, _, _ = C.conferir(evo, cola, 1)  # o .docx atual tem 2 folhas: tem de acusar
            self.assertTrue(any("2 página(s) para 1 leito" in e for e in erros), erros)

if __name__ == "__main__":
    unittest.main()
