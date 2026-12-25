# -*- coding: utf-8 -*-
"""Nota de admissão em A4 (19/10/2026). Rodar: python3 -m unittest discover -s tests"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import gerar_admissao as GA  # noqa: E402

from docx import Document  # noqa: E402

NOTA = RAIZ / "tests" / "fixtures" / "admissao-ficticia.txt"


class Admissao(unittest.TestCase):
    def test_a4_margens_e_negrito(self):
        with tempfile.TemporaryDirectory() as tmp:
            saida = Path(tmp) / "a.docx"
            GA.gerar(NOTA, saida)
            doc = Document(str(saida))
        s = doc.sections[0]
        self.assertAlmostEqual(s.page_width.cm, 21.0, places=1)
        self.assertAlmostEqual(s.page_height.cm, 29.7, places=1)
        self.assertAlmostEqual(s.left_margin.cm, 1.25, places=2)
        self.assertAlmostEqual(s.right_margin.cm, 1.34, places=2)
        self.assertAlmostEqual(s.top_margin.cm, 2.5, places=2)
        negritos = [r.text for p in doc.paragraphs for r in p.runs if r.bold]
        for esperado in ("98 - PACIENTE FICTÍCIO DE ADMISSÃO", "ADMISSÃO UTI 2 - 01-01-26", "HPMA:", "ALERGIAS:",
                         "Dispositivos:", "FC:", "- Urina I (01/01/26):", "1. Infeccioso:", "2. Hemodinâmico:"):
            self.assertIn(esperado, negritos)
        self.assertNotIn("- Mantida ceftriaxona 2 g EV 1x/dia; urocultura e hemoculturas colhidas.", negritos)

    def test_titulo_do_exame_nas_duas_formas(self):
        for titulo in ("Exame físico:", "Exame Físico Geral:"):
            with self.subTest(titulo), tempfile.TemporaryDirectory() as tmp:
                nota = Path(tmp) / "n.txt"
                nota.write_text(NOTA.read_text(encoding="utf-8").replace("Exame físico:", titulo), encoding="utf-8")
                GA.gerar(nota, Path(tmp) / "a.docx")
                paragrafos = Document(str(Path(tmp) / "a.docx")).paragraphs
                self.assertEqual([[r.bold for r in p.runs] for p in paragrafos if p.text == titulo], [[True]])
                # a linha do exame não herda o negrito dos rótulos dos sinais vitais
                self.assertEqual([r.bold for p in paragrafos if p.text.startswith("- Pele") for r in p.runs], [False])

    def test_dose_no_uso_e_erro(self):  # a dose do antibiótico mora no Plano
        with tempfile.TemporaryDirectory() as tmp:
            nota = Path(tmp) / "n.txt"
            nota.write_text(NOTA.read_text(encoding="utf-8").replace("Sim - Ceftriaxona (", "Sim - Ceftriaxona 2 g EV ("),
                            encoding="utf-8")
            GA.gerar(nota, Path(tmp) / "a.docx")
            erros, _ = GA.conferir_admissao(Path(tmp) / "a.docx")
        self.assertEqual(len([e for e in erros if "Uso" in e and "Ceftriaxona 2 g EV" in e]), 1, erros)

    def test_nome_do_arquivo_com_barra_e_turno_no_titulo(self):
        with tempfile.TemporaryDirectory() as tmp:
            nota = Path(tmp) / "n.txt"
            nota.write_text("7 - FULANO\nADMISSÃO UTI 2 - 31/12/25 NOTURNO\n", encoding="utf-8")
            self.assertEqual(GA.nome_do_cabecalho(nota), "31-12-25-uti2-admissao-leito07.docx")

    def test_nome_do_arquivo_pelo_cabecalho(self):
        self.assertEqual(GA.nome_do_cabecalho(NOTA), "01-01-26-uti2-admissao-leito98.docx")

    def erros_da_nota(self, *trocas):
        """Os erros da conferência na nota fictícia com estas trocas de texto."""
        txt = NOTA.read_text(encoding="utf-8")
        for velho, novo in trocas:
            self.assertIn(velho, txt)
            txt = txt.replace(velho, novo)
        with tempfile.TemporaryDirectory() as tmp:
            nota = Path(tmp) / "n.txt"
            nota.write_text(txt, encoding="utf-8")
            GA.gerar(nota, Path(tmp) / "a.docx")
            return GA.conferir_admissao(Path(tmp) / "a.docx")[0]

    def test_conferencia_pega_interrogacao(self):
        for velho, novo in (("FC: 112 bpm", "FC: ? bpm"), ("FC: 112 bpm", "FC: 12? bpm"), ("(D1, I:", "(D?, I:"),
                            ("HPMA: febre", "HPMA: Não informado; febre"), ("HAS, DM2.", "HAS...")):
            with self.subTest(novo):
                [erro] = self.erros_da_nota((velho, novo))
                self.assertIn("linha ou valor sem dado fica de fora e vai para o Conferir (docs/BRIEFING.md, Admissão)", erro)
                self.assertIn(novo.split(";")[0], erro)

    def test_nota_de_leitura_e_erro(self):  # vai para o Conferir, como na evolução
        for velho, novo in (("HPMA: febre", "HPMA: ilegível; febre"), ("FC: 112 bpm", "FC: ilegível bpm"),
                            ("FC: 112 bpm", "FC: 112 bpm (rasurado)"), ("FC: 112 bpm", "FC: não registrado")):
            with self.subTest(novo):
                [erro] = self.erros_da_nota((velho, novo))
                self.assertIn("linha ou valor sem dado fica de fora e vai para o Conferir (docs/BRIEFING.md, Admissão)", erro)

    def test_rotulo_vazio_e_erro(self):  # 13 e 20/12/2026: a admissão chega preenchida, sem rótulo para ele completar
        for velho, novo in (("ALERGIAS: nega", "ALERGIAS:"), ("Peso: 70 kg | Altura: 1,65 m.", "Peso:"),
                            ("FC: 112 bpm", "FC:"), ("NPT: Não.", "NPT:"), ("ECG 14.", "ECG 14.\n- Sistema Endócrino:"),
                            ("- Urina I (01/01/26): leucocitúria, nitrito positivo.\n", ""),
                            ("2. Hemodinâmico: noradrenalina para meta PAM >= 65 mmHg.", "2. Hemodinâmico:")):
            with self.subTest(novo or velho):
                [erro] = self.erros_da_nota((velho, novo))
                self.assertIn("rótulo sem dado", erro)

    def test_rotulo_com_o_dado_embaixo_passa(self):
        self.assertEqual(self.erros_da_nota(("Antecedentes: HAS, DM2.", "Antecedentes:\n- HAS\n- DM2"),
                                            ("- Urina I", "Exames Externos:\n- Urina I")), [])

    @unittest.skipUnless(shutil.which("soffice") and shutil.which("pdfinfo"), "sem LibreOffice")
    def test_limpa_cabe_em_uma_folha(self):
        with tempfile.TemporaryDirectory() as tmp:
            GA.gerar(NOTA, Path(tmp) / "a.docx")
            erros, n = GA.conferir_admissao(Path(tmp) / "a.docx")
        self.assertEqual(erros, [])
        self.assertEqual(n, 1)

    def test_gerar_de_novo_guarda_a_versao_anterior(self):  # PENDENTE §2, conferido em 11/11/2026
        with tempfile.TemporaryDirectory() as tmp:
            for _ in range(2):
                subprocess.run([sys.executable, str(RAIZ / "gerador" / "gerar_admissao.py"), str(NOTA), tmp],
                               capture_output=True, text=True, timeout=300)
            guardados = list(Path(tmp).glob("historico/*/01-01-26-uti2-admissao-leito98.docx"))
            self.assertTrue((Path(tmp) / "01-01-26-uti2-admissao-leito98.docx").exists())
        self.assertEqual(len(guardados), 1)


if __name__ == "__main__":
    unittest.main()
