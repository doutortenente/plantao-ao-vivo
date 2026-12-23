# -*- coding: utf-8 -*-
"""Formato de entrega pedido em 02/11/2026 (o bloco numa linha só foi desfeito em 29/11/2026: um item por linha), sem "Ingesta hídrica",
séries com "=>", UR e CR seriais na linha dos eletrólitos (eletrólitos sem série) e, na ficha-cola, sem aferição
de glicemia nem escala de correção. Rodar: python3 -m unittest discover -s tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
sys.path.insert(0, str(RAIZ / "skills" / "sasi-ingest-export" / "scripts"))
import build_passagem as motor  # noqa: E402
import ficha_cola  # noqa: E402
import gerar_docx  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))


class WordDaEvolucao(unittest.TestCase):
    """Pedido de 19/12/2026, cobrado de novo em 23/12/2026: a evolução sai sem traço, sem quebra de página e sem recuo."""

    @classmethod
    def setUpClass(cls):
        from docx import Document
        cls.plantao = json.loads(json.dumps(EXEMPLO))  # dois leitos: com um só não há o que separar
        cls.plantao["leitos"].append(dict(cls.plantao["leitos"][0], leito="98"))
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "evo.docx"
            gerar_docx.gerar_evolucoes(cls.plantao, caminho)
            cls.paragrafos = Document(caminho).paragraphs

    def test_sem_traco(self):
        from docx.oxml.ns import qn
        com_traco = [p.text for p in self.paragrafos
                     if p._p.pPr is not None and p._p.pPr.find(qn("w:pBdr")) is not None]
        self.assertEqual(com_traco, [])


    def test_sem_quebra_de_pagina_e_um_paragrafo_vazio_entre_os_leitos(self):
        from docx.oxml.ns import qn
        quebras = [p.text for p in self.paragrafos if p.paragraph_format.page_break_before
                   or any(br.get(qn("w:type")) == "page" for br in p._p.iter(qn("w:br")))]
        self.assertEqual(quebras, [])
        textos = [p.text for p in self.paragrafos]
        cabecalhos = [i for i, t in enumerate(textos) if t.startswith("LEITO ")]
        self.assertEqual((len(cabecalhos), cabecalhos[0]), (2, 0))
        for i in cabecalhos[1:]:  # o que separa um leito do outro é um parágrafo vazio, como no Word de 19/12/2026
            self.assertEqual((textos[i - 1], bool(textos[i - 2])), ("", True), textos[i])


    def test_sem_recuo(self):
        com_recuo = [p.text for p in self.paragrafos
                     if p.paragraph_format.left_indent or p.paragraph_format.first_line_indent]
        self.assertEqual(com_recuo, [])


    def test_cabecalho_do_leito_nao_fica_sozinho_no_pe_da_pagina(self):
        for i, p in enumerate(self.paragrafos):
            if p.text.startswith("LEITO "):  # nome, linha de idade e 1º título andam juntos com a 1ª linha do leito
                presos = [q.paragraph_format.keep_with_next for q in self.paragrafos[i:i + 3]]
                self.assertEqual(presos, [True, True, True], p.text)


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
        linhas = motor.compactar(["PAS: 120 - 100 mmHg", "Peso: 73 kg | Altura: 156 cm",
                                  "Diurese: 1.200 ml", "Débito urinário: 1,37 ml/kg/h em 12 h", "BH: + 232 ml"])
        self.assertEqual(linhas, ["PAS: 120 - 100 mmHg", "Peso: 73 kg | Altura: 156 cm",
                                  "Diurese: 1.200 ml | Débito urinário: 1,37 ml/kg/h em 12 h", "BH: + 232 ml"])

    def test_motor_guarda_as_linhas_separadas(self):
        r = motor.compute_leito(self.leito, self.meta)  # quem junta é o compactar, na hora de imprimir
        self.assertGreater(len(r["secoes"][0][1]), 5)
        self.assertFalse(any("Ingesta" in l for l in r["secoes"][0][1]))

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
        nora = [l for l in r["secoes"][0][1] if l.startswith("Noradrenalina")]
        self.assertTrue(nora and "=>" in nora[0] and "->" not in nora[0], nora)

    def test_creatinina_com_as_duas_setas(self):
        import peso
        self.assertEqual(peso.creatinina(["UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 138"]), (1.7, 1.3))
        self.assertEqual(peso.creatinina(["CR: 1,3 -> 1,7 mg/dl"]), (1.7, 1.3))  # evolução antiga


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
