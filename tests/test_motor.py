# -*- coding: utf-8 -*-
"""Testes do motor. Rodar: python3 -m unittest discover -s tests"""
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import evolucao as m  # noqa: E402


def secao(r, qual):
    """Linhas da seção pelo id ("vitais", "laboratorio"…); [] se ela não saiu."""
    return next((linhas for i, _, linhas in r["secoes"] if i == qual), [])


class Classificacao(unittest.TestCase):
    def test_evacuacao_nao_cai_em_ev(self):
        self.assertEqual(m.classify("evacuação"), "perda")

    def test_soro_ev_ganho(self):
        self.assertEqual(m.classify("soro EV"), "ganho")

    def test_uf_e_residuo_perda(self):
        self.assertEqual(m.classify("UF"), "perda")
        self.assertEqual(m.classify("resíduo gástrico"), "perda")

    def test_diurese_em_ganho_reclassificada(self):
        b = m.calc_balanco([{"nome": "diurese", "ml": 500}], [])
        self.assertEqual(b["perda_total"], 500)
        self.assertTrue(any("RECLASSIFICADO" in a for a in b["avisos"]))


class Balanco(unittest.TestCase):
    def test_soma_celulas_nao_rodape(self):
        # caso real 11/10/2026: UF 70 ml/h x 4 + 80 ml/h x 8 = 920 (folha dizia 960)
        leito = {"leito": "10", "nome": "X", "ganhos": [{"nome": "dieta", "ml": 702.5}],
                 "perdas": [{"nome": "UF", "serie": [70] * 4 + [80] * 8}],
                 "conferencia_enfermagem": {"perdas": 960}}
        r = m.compute_leito(leito)
        self.assertEqual(r["balanco"]["perda_total"], 920)
        self.assertTrue(any("folha diz 960" in a for a in r["avisos"]))
        txt = "\n".join(secao(r, "vitais"))
        self.assertIn("BH: - 217,5 ml", txt)
        self.assertNotIn("960", txt)  # divergência nunca entra no bloco


class RevisaoDe21Out(unittest.TestCase):
    """Achados da revisão adversarial final (21/10/2026)."""

    def test_hora_com_minutos_e_24(self):
        self.assertEqual([m.ler_hora(x) for x in ("7h30", "07:30", "7 h", "24", "25")], ["07", "07", "07", "00", None])

    def test_milhar_em_ml(self):
        self.assertEqual(m._num("1.450", ml=True), (1450.0, None))
        self.assertEqual(m._num("1.450"), (1.45, None))  # vital: ponto é decimal
        self.assertEqual(m._num(True), (None, "?"))
        b = m.calc_balanco([{"nome": "SF", "serie": {"07": "1.450", "09": 50}}, {"nome": "dieta", "ml": "1.000"}], [])
        self.assertEqual(b["ganho_total"], 2500)

    def test_serie_fora_do_formato_avisa(self):
        b = m.calc_balanco([], [{"nome": "diurese", "serie": {"x": 100, "y": 50}}, {"nome": "dreno", "serie": "abc"}])
        self.assertEqual(b["perda_total"], 150)
        self.assertTrue(any("chave que não é hora (x, y)" in a for a in b["avisos"]), b["avisos"])
        self.assertTrue(any("'dreno': série em formato inválido" in a for a in b["avisos"]), b["avisos"])

    def test_agregado_conferido_contra_o_limiar(self):
        self.assertEqual(m.resumo_vital("TAX", {"max": 38.6, "min": 36.2, "flag": 3})[2], ["[3x > 37,8]"])
        self.assertEqual(m.resumo_vital("Dx", {"max": 160, "min": 54, "flag": 2})[2], ["[2x < 70]"])
        _, _, flags, avisos, _ = m.resumo_vital("PAM", {"max": 90, "min": 58})
        self.assertEqual(flags, [])
        self.assertTrue(any("passa do limiar < 65 sem a contagem" in a for a in avisos), avisos)
        _, _, flags, avisos, _ = m.resumo_vital("TAX", {"max": 38.6, "min": 35.0, "flag": 3})
        self.assertEqual(flags, [])
        self.assertTrue(any("sem saber o limiar" in a for a in avisos), avisos)
        self.assertTrue(any("ilegível no agregado" in a for a in m.resumo_vital("PAS", {"max": "?", "min": 88})[3]))

    def test_rodape_em_texto_e_ilegivel(self):
        ex = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        ex["leitos"][0]["conferencia_enfermagem"] = {"ganhos": "?", "bh": "1.000"}
        _, avisos = m.build(ex)
        self.assertIn('L99: CONFERÊNCIA — Ganhos: rodapé ilegível ("?"), não conferido', avisos)
        self.assertTrue(any("CONFERÊNCIA — BH: folha diz 1.000," in a for a in avisos), avisos)


class Vitais(unittest.TestCase):
    def test_separador_e_flags(self):
        leito = {"leito": "1", "nome": "X", "sup_o2": "AA",
                 "vitais": {"PAD": [60, 49, 47], "SpO2": [96, 91, "?"], "Dx": [120, "< 20", 250]}}
        linhas = secao(m.compute_leito(leito), "vitais")
        self.assertIn("PAD: 60 - 47 mmHg [2x < 50]", linhas)
        self.assertIn("SpO2: 96 - 91 % (AA) [1x < 92]", linhas)
        self.assertIn("Dx: 250 / 120 / < 20 mg/dl [1x > 180] [1x < 70]", linhas)
        self.assertFalse(any("–" in l for l in linhas))

    def test_vm_em_linha_propria(self):
        leito = {"leito": "1", "nome": "X", "sup_o2": "VM por TQT, PCV, PEEP 7, FiO2 40 %",
                 "vitais": {"SpO2": [95, 97], "Dx": [140]}}
        linhas = secao(m.compute_leito(leito), "vitais")
        self.assertIn("SpO2: 97 - 95 %", linhas)
        self.assertEqual(linhas[-1], "Sup O2: VM por TQT, PCV, PEEP 7, FiO2 40 %")

    def test_outra_perda_com_o_nome_da_folha(self):
        leito = {"leito": "1", "nome": "X", "ganhos": [{"nome": "soro EV", "ml": 450}],
                 "perdas": [{"nome": "resíduo gástrico", "ml": 50}], "outros_balanco": ["PVC: 8 mmHg"]}
        r = m.compute_leito(leito)
        self.assertEqual(secao(r, "vitais"), ["resíduo gástrico: 50 ml", "PVC: 8 mmHg", "BH: + 400 ml"])
        self.assertEqual(r["celulas"]["balanco"][0], ("Resíduo gástrico", "50 ml"))  # a grade da ficha não muda

    def test_infusoes_depois_do_bh_so_com_as_doses(self):
        dados = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        linhas = secao(m.compute_leito(dados["leitos"][0], dados["meta"]), "vitais")
        self.assertEqual(linhas[-3:], ["BH: + 400 ml", "Infusões:", "-- Noradrenalina: 0 => 0,08 => 0,05 mcg/kg/min"])

    def test_sem_bomba_nao_tem_infusoes(self):
        self.assertNotIn("Infusões:", secao(m.compute_leito({"leito": "1", "vitais": {"PAS": [120]}}), "vitais"))

    def test_titulos_do_briefing(self):
        r = m.compute_leito({"leito": "1", "nome": "X", "laboratorio": ["HB: 9"], "conduta": ["1. X: y"]})
        titulos = [t for _, t, _ in r["secoes"]]
        self.assertIn("Laboratório:", titulos)
        self.assertIn("Plano terapêutico e Condutas:", titulos)


class Exemplo(unittest.TestCase):
    def test_exemplo_roda(self):
        dados = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        txt, avisos = m.build(dados)
        self.assertTrue(txt.startswith("99 - PACIENTE FICTÍCIO DE EXEMPLO\nEVOLUÇÃO DIURNA UTI 2 01/01/26\n"), txt[:90])
        self.assertIn("BH: + 400 ml", txt)


class PesoAltura(unittest.TestCase):
    """Peso e altura do cabeçalho da ficha-cola saem prontos do motor; o que falta ou não se lê sai "?"."""

    def test_o_que_a_ficha_mostra(self):
        casos = [({"peso_kg": 72.5, "altura_cm": 172}, ("72,5 kg", "172 cm")),
                 ({"peso_kg": "66,5"}, ("66,5 kg", "?")),
                 ({"altura_cm": 165}, ("?", "165 cm")),  # a altura vale mesmo sem o kg
                 ({"peso_kg": "?", "altura_cm": 0}, ("?", "?")),
                 ({"peso_kg": "nan", "altura_cm": "inf"}, ("?", "?")),  # o float() lê os dois; medida não são
                 ({}, ("?", "?"))]
        for medidas, esperado in casos:
            with self.subTest(medidas=medidas):
                self.assertEqual(m.compute_leito({"leito": "1", "nome": "X", **medidas})["peso_altura"], esperado)


class CelulasDaGrade(unittest.TestCase):
    """O que vai para a grade da ficha-cola sai do motor como dado, não como linha de texto."""

    def test_celulas_do_exemplo(self):
        dados = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        cel = m.compute_leito(dados["leitos"][0], dados["meta"])["celulas"]
        self.assertEqual(cel["vitais"], {
            "PAS": {"valor": "132 - 88", "flags": ["1x < 90"]},
            "PAD": {"valor": "70 - 47", "flags": ["2x < 50"]},
            "PAM": {"valor": "90 - 60", "flags": ["2x < 65"]},
            "FC": {"valor": "112 - 88", "flags": ["5x > 100"]},
            "FR": {"valor": "24 - 18", "flags": ["4x > 20"]},
            "SpO2": {"valor": "96 - 91", "flags": ["1x < 92"]},
            "TAX": {"valor": "38,2 - 36,4", "flags": ["2x > 37,8"]},
            "Dx": {"valor": "212 / 168 / 154 / 140", "flags": ["1x > 180"]},
        })
        self.assertEqual(cel["balanco"], [("Evacuação", "ausente (última 30/12)"), ("Diurese", "1.450 ml"),
                                          ("Resíduo gástrico", "50 ml"), ("BH", "+400 ml")])

    def test_pontuacao_no_nome_da_perda_e_na_evacuacao(self):
        leito = {"leito": "1", "nome": "X", "evacuacao": "2x [melena]", "ganhos": [{"nome": "soro EV", "ml": 1000}],
                 "perdas": [{"nome": "dreno | tórax", "ml": 200}, {"nome": "dreno: tórax", "ml": 400}]}
        self.assertEqual(m.compute_leito(leito)["celulas"]["balanco"],
                         [("Evacuação", "2x [melena]"), ("Dreno | tórax", "200 ml"), ("Dreno: tórax", "400 ml"),
                          ("BH", "+400 ml")])

    def test_texto_livre_nao_cria_nem_apaga_celula(self):
        leito = {"leito": "1", "nome": "X", "dieta": "SNE | água: 200 ml 6/6 h", "vitais": {"SpO2": [96, 95]},
                 "sup_o2": "cateter | FC: 3 L/min", "ganhos": [{"nome": "soro EV", "ml": 500}],
                 "perdas": [{"nome": "diurese", "ml": 100}],
                 "outros_balanco": ["PVC: 8 | SF 0,9%: 20 ml/h", "BH: + 400 ml"]}
        r = m.compute_leito(leito)
        self.assertEqual(r["celulas"], {"vitais": {"SpO2": {"valor": "96 - 95", "flags": []}},
                                        "balanco": [("Diurese", "100 ml"), ("BH", "+400 ml")]})
        for linha in ("SpO2: 96 - 95 % (cateter | FC: 3 L/min)", "Dieta: SNE | água: 200 ml 6/6 h",
                      "PVC: 8 | SF 0,9%: 20 ml/h"):  # na evolução, o texto continua inteiro
            self.assertIn(linha, secao(r, "vitais"))


if __name__ == "__main__":
    unittest.main()
