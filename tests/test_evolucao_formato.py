# -*- coding: utf-8 -*-
"""Texto da evolução (05/12/2026, "melhore a formatação"): gaso com os 7 itens, decimais, exame, plano e Sup O2.
Rodar: python3 -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "skills" / "sasi-ingest-export" / "scripts"))
import build_passagem as M  # noqa: E402


class Gaso(unittest.TestCase):
    def test_so_os_sete_na_ordem_do_briefing(self):
        # Linha real do leito 04 em 05/12/2026: P/F e glicose do gasômetro tinham entrado.
        linha = ("Gaso (05/12 00:34): pH 7,478 / pCO2 35,5 / pO2 56,4 / HCO3 26,5 / BE 2,8 / Lactato 1,7 / "
                 "SatO2 91,1 % / pO2/FiO2 270 / Glicose 102")
        self.assertEqual(M.lab_limpo(linha), "Gaso (05/12 00:34): pH 7,478 / pCO2 35,5 / pO2 56,4 / HCO3 26,5 / "
                                             "BE 2,8 / SatO2 91,1 % / Lactato 1,7")

    def test_eletrolitos_e_hb_do_gasometro_saem(self):
        linha = "Gaso: pH 7,35 / pCO2 40 / pO2 80 / Na 126 / K 3,1 / Hb 10,6 / Hct 31 / BE-ecf -2,0 / SO2% 95 / Lac 2,1"
        self.assertEqual(M.lab_limpo(linha), "Gaso: pH 7,35 / pCO2 40 / pO2 80 / BE -2,0 / SatO2 95 / Lactato 2,1")

    def test_ja_limpa_nao_muda(self):
        linha = "Gaso: pH 7,40 / pCO2 40 / pO2 90 / HCO3 24 / BE 0 / SatO2 97 % / Lactato 1,0"
        self.assertEqual(M.lab_limpo(linha), linha)

    def test_a_hora_da_coleta_nunca_sai_do_rotulo(self):  # 05/12/2026: "não tire essa porra"
        for rotulo in ("Gaso (05/12 00:34):", "Gaso A (05/12 00:34):", "Gaso (?):", "Gaso (05/12 ?):"):
            self.assertEqual(M.lab_limpo(f"{rotulo} pH 7,31 / Na 126 / Lac 3,1"), f"{rotulo} pH 7,31 / Lactato 3,1")


    def test_item_com_dois_pontos(self):  # revisão 20/12/2026: "pCO2: 34" sumia e o Na ficava
        self.assertEqual(M.lab_limpo("Gaso (05/12 00:34): pH 7,31 / pCO2: 34 / Na 126"),
                         "Gaso (05/12 00:34): pH 7,31 / pCO2 34")
        self.assertEqual(M.lab_limpo("Gaso (05/12 00:34): pH: 7,31 / pCO2: 34 / Na: 126"),
                         "Gaso (05/12 00:34): pH 7,31 / pCO2 34")

    def test_rotulo_gasometria_e_maiusculo(self):  # revisão 20/12/2026: Na e K do gasômetro passavam
        self.assertEqual(M.lab_limpo("Gasometria arterial (05/12 00:34): pH 7,31 / Na 126 / K 3,1"),
                         "Gasometria arterial (05/12 00:34): pH 7,31")
        self.assertEqual(M.lab_limpo("GASO (05/12 00:34): pH 7,31 / Na 126"), "GASO (05/12 00:34): pH 7,31")


class Decimais(unittest.TestCase):
    def test_sem_zero_a_direita(self):
        self.assertEqual(M.lab_limpo("HB: 9,70 => 9,30 g/dl | HT: 27,80 => 44,00 % | PLAQ: 318.000 => 287.000 /mm3"),
                         "HB: 9,7 => 9,3 g/dl | HT: 27,8 => 44 % | PLAQ: 318.000 => 287.000 /mm3")

    def test_cr_k_mg_guardam_uma_casa(self):
        self.assertEqual(M.lab_limpo("UR: 66,0 => 70,0 mg/dl | CR: 1,00 => 1,10 mg/dl | NA: 137,0 | K: 4,0 | "
                                     "MG: 2,00 | CAI: 1,20"),
                         "UR: 66 => 70 mg/dl | CR: 1,0 => 1,1 mg/dl | NA: 137 | K: 4,0 | MG: 2,0 | CAI: 1,2")

    def test_outros_fica_como_veio(self):
        linha = "Outros: Troponina 0,010 => 0,010 ng/ml | INR 1,10"
        self.assertEqual(M.lab_limpo(linha), linha)


class Exame(unittest.TestCase):
    def test_espacos_barras_e_ponto(self):
        self.assertEqual(M.exame_limpo("- ACV:  RCR em 2T,\tBCNF sem sopros//Perfusão periférica preservada"),
                         "- ACV: RCR em 2T, BCNF sem sopros // Perfusão periférica preservada.")

    def test_rotulo_como_ele_escreveu(self):
        self.assertEqual(M.exame_limpo("Neurológico: ECG 15, sem déficits focais."),
                         "Neurológico: ECG 15, sem déficits focais.")


    def test_hora_no_corpo_nao_vira_rotulo(self):  # revisão 20/12/2026: "14:30" virava "14: 30"
        self.assertEqual(M.exame_limpo("Reavaliado às 14:30 sem déficit"), "Reavaliado às 14:30 sem déficit.")


class Plano(unittest.TestCase):
    def test_duas_ordens_na_linha_do_tema_viram_topicos(self):
        self.assertEqual(M.conduta_limpa(["2. Neuropsíquico: medidas para delirium; estímulo à sedestação."]),
                         ["2. Neuropsíquico:", "- Medidas para delirium;", "- Estímulo à sedestação."])

    def test_uma_ordem_fica_na_linha(self):
        self.assertEqual(M.conduta_limpa(["3. Infeccioso: mantido Rocefin (D10; I: 25/11)."]),
                         ["3. Infeccioso: mantido Rocefin (D10; I: 25/11)."])

    def test_topico_com_duas_ordens(self):
        self.assertEqual(M.conduta_limpa(["1. Respiratório:", "- Fisioterapia intensificada; desmame de BiPAP;"]),
                         ["1. Respiratório:", "- Fisioterapia intensificada;", "- Desmame de BiPAP;"])

    def test_profilaxias_numa_linha(self):
        l = "5. Profilaxias: TEV: Clexane 40 mg SC 1x/dia; LAMG: Pantozol 40 mg EV; cabeceira 30º."
        self.assertEqual(M.conduta_limpa([l]), [l])


    def test_subitens_das_profilaxias_nao_quebram(self):  # revisão 20/12/2026
        linhas = ["5. Profilaxias:", "- Enoxaparina 40 mg SC; pantoprazol 40 mg EV.", "6. Renal: diurético."]
        self.assertEqual(M.conduta_limpa(linhas), linhas)


class Bloco(unittest.TestCase):
    LEITO = {"leito": "04", "nome": "TESTE", "vitais": {"SpO2": [98, 90], "Dx": [174, 80]},
             "laboratorio": ["HB: 14,60 => 15,50 g/dl"], "impressao": ["SARA."], "conduta": ["1. Resp: CNAF."]}

    def test_vni_em_linha_propria(self):
        r = M.compute_leito(dict(self.LEITO, sup_o2="CNAF FiO2 40 % · VNI às 11 e 17 h"), {"janela": "24 h"})
        bloco = r["secoes"][0][1]
        self.assertIn("Sup O2: CNAF FiO2 40 % · VNI às 11 e 17 h", bloco)
        self.assertFalse(any(l.startswith("SpO2") and "(" in l for l in bloco))

    def test_cateter_continua_entre_parenteses(self):
        r = M.compute_leito(dict(self.LEITO, sup_o2="cateter O2 2 l/min"), {"janela": "24 h"})
        self.assertTrue(any(l.startswith("SpO2") and "(cateter O2 2 l/min)" in l for l in r["secoes"][0][1]))

    def test_seis_secoes_mesmo_sem_eventos(self):
        r = M.compute_leito(dict(self.LEITO, exame_fisico=["- Geral: corado."]), {"janela": "24 h"})
        titulos = [t for t, _ in r["secoes"]]
        self.assertEqual(titulos[1:], ["Laboratório:", "Exame físico:", "Evolução / Eventos 24 h:",
                                       "Impressão / Problemas ativos:", "Plano terapêutico e Condutas:"])
        self.assertEqual(dict(r["secoes"])["Evolução / Eventos 24 h:"], [])


if __name__ == "__main__":
    unittest.main()
