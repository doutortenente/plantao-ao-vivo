# -*- coding: utf-8 -*-
"""Formato de entrega pedido em 02/11/2026 (o bloco numa linha só foi desfeito em 29/11/2026: um item por linha), sem "Ingesta hídrica",
séries com "=>", bombas em Infusões, só com as doses, e, na ficha-cola, sem aferição de glicemia nem escala de correção. Rodar: python3 -m unittest discover -s tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import evolucao as motor  # noqa: E402
import ficha_cola  # noqa: E402
import gerar_docx  # noqa: E402


def secao(r, qual):
    """Linhas da seção pelo id ("vitais", "laboratorio"…); [] se ela não saiu."""
    return next((linhas for i, _, linhas in r["secoes"] if i == qual), [])

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))


class BlocoCompacto(unittest.TestCase):
    def setUp(self):
        self.leito, self.meta = EXEMPLO["leitos"][0], EXEMPLO["meta"]

    def test_um_item_por_linha_sem_ingesta(self):  # 29/11/2026: o Dr. desfez a linha única à mão (L02 e L03)
        txt, _ = motor.render_leito(self.leito, self.meta)
        linhas = txt.split("\n")
        i = next(i for i, l in enumerate(linhas) if l.startswith("Sinais vitais + balanço"))
        bloco = linhas[i + 1:linhas.index("", i)]
        self.assertTrue(bloco[0].startswith("PAS: ") and " | " not in bloco[0], bloco)
        self.assertTrue(bloco[1].startswith("PAD: "), bloco)
        self.assertIn("Dieta: enteral 50 ml/h", bloco)
        self.assertTrue(any(l.startswith("BH: ") for l in bloco), bloco)
        self.assertNotIn("Ingesta", txt)

    def test_diurese_e_debito_na_mesma_linha(self):
        linhas = motor.compactar(["PAS: 120 - 100 mmHg", "Dieta: geral VO",
                                  "Diurese: 1.200 ml", "Débito urinário: 1,37 ml/kg/h em 12 h", "BH: + 232 ml"])
        self.assertEqual(linhas, ["PAS: 120 - 100 mmHg", "Dieta: geral VO",
                                  "Diurese: 1.200 ml | Débito urinário: 1,37 ml/kg/h em 12 h", "BH: + 232 ml"])

    def test_motor_guarda_as_linhas_separadas(self):
        r = motor.compute_leito(self.leito, self.meta)  # quem junta é o compactar, na hora de imprimir
        self.assertGreater(len(secao(r, "vitais")), 5)
        self.assertFalse(any("Ingesta" in l for l in secao(r, "vitais")))

    def test_ficha_sem_ganhos_no_balanco(self):
        r = motor.compute_leito(self.leito, self.meta)
        _, bal = ficha_cola.celulas_da_grade(r)
        self.assertFalse(any(k == "Ganhos" for k, _ in bal))

    def test_word_da_evolucao_tem_um_paragrafo_por_item(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "evo.docx"
            gerar_docx.gerar_evolucoes(EXEMPLO, caminho)
            pars = [p.text for p in Document(caminho).paragraphs]
        i = next(i for i, t in enumerate(pars) if t.startswith("Sinais vitais + balanço"))
        self.assertTrue(pars[i + 1].startswith("PAS: ") and " | " not in pars[i + 1], pars[i + 1])
        self.assertTrue(pars[i + 2].startswith("PAD: "), pars[i + 2])

    def test_bomba_com_seta_nova(self):
        r = motor.compute_leito(self.leito, self.meta)
        nora = [l for l in secao(r, "vitais") if l.startswith("-- Noradrenalina")]
        self.assertTrue(nora and "=>" in nora[0] and "->" not in nora[0], nora)

    def test_bloco_sem_peso(self):  # o peso mora nos antecedentes
        r = motor.compute_leito(self.leito, self.meta)
        self.assertFalse(any("Peso" in l or "Altura" in l for l in secao(r, "vitais")))
        self.assertIn("Peso: 70 kg | Altura: 172 cm", secao(r, "antecedentes"))

    def test_creatinina_com_as_duas_setas(self):
        import peso
        self.assertEqual(peso.creatinina(["UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 138"]), (1.7, 1.3))
        self.assertEqual(peso.creatinina(["CR: 1,3 -> 1,7 mg/dl"]), (1.7, 1.3))  # evolução antiga


class RotuloNoWord(unittest.TestCase):
    def test_ate_onde_vai_o_negrito(self):
        from docx import Document
        for linha, rotulo in (("- Pele e mucosas:corado", "- Pele e mucosas:"), ("- Geral: corado.", "- Geral:"),
                              ("PCR:12 mg/dl", "PCR:"),
                              ("Gaso arterial (01/01 05:40): pH 7,31", "Gaso arterial (01/01 05:40):"),
                              ("TC de crânio às 10:30 sem sangramento", "")):
            with self.subTest(linha=linha):
                p = Document().add_paragraph()
                gerar_docx.rotulo_valor(p, linha)
                self.assertEqual("".join(r.text for r in p.runs if r.bold), rotulo)
                self.assertEqual(p.text, linha)


class FichaSemGlicemia(unittest.TestCase):
    def test_tira_aferição_e_correção(self):
        linhas = [["ENDÓCRINO", ["Synthroid (levotiroxina) 50 mcg => 05 · Humalog conforme Dx",
                                 "**G50% 4 amp EV se Dx < 70**"]],
                  ["SN", ["Dextrostix 6/6 h"]],
                  ["CV", ["AAS 100 mg => 13"]]]
        self.assertEqual(ficha_cola.sem_glicemia(linhas), [["ENDÓCRINO", ["Synthroid (levotiroxina) 50 mcg => 05"]],
                                                           ["CV", ["AAS 100 mg => 13"]]])

    def test_insulina_em_horário_fixo_fica(self):
        linhas = [["ENDÓCRINO", ["Lantus (glargina) 10 UI SC => 22", "Insulina regular em BIC 2 UI/h"]]]
        self.assertEqual(ficha_cola.sem_glicemia(linhas), linhas)


if __name__ == "__main__":
    unittest.main()
