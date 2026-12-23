# -*- coding: utf-8 -*-
"""Parser de laboratório (beta), com laudo fictício. Rodar: python3 -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "skills" / "sasi-ingest-export" / "scripts"))
import labs  # noqa: E402

LAUDO = (RAIZ / "tests" / "fixtures" / "laudo-ficticio.txt").read_text(encoding="utf-8")
ANTERIOR = ["HB: 11,2 g/dl | HT: 33 % | PLAQ: 210.000 /mm3", "LEUCO: 16.200 /mm3 (seg 80 % / bast 2 %)",
            "UR: 58 mg/dl", "CR: 1,3 mg/dl"]


class Labs(unittest.TestCase):
    def test_monta_secao_do_briefing_com_series(self):
        linhas, avisos = labs.ler_laudo(LAUDO, ANTERIOR)
        self.assertEqual(linhas, [
            "HB: 11,2 => 10,8 g/dl | HT: 33 => 32 % | PLAQ: 210.000 => 180.000 /mm3",
            "LEUCO: 16.200 => 18.400 /mm3 (seg 82 % / bast 6 %)",
            "UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12",
            "Gaso (01/01 05:40): pH 7,31 / pCO2 34 / HCO3 17 / BE -8 / Lactato 3,1",
        ])
        self.assertEqual(avisos, [])

    def test_amostra_maquina_fica_fora(self):
        valores, _ = labs.extrair(LAUDO)
        self.assertEqual(valores["K"], "4,8")
        self.assertEqual(valores["NA"], "138")

    def test_sem_anterior_sem_seta(self):
        linhas, _ = labs.ler_laudo(LAUDO)
        self.assertTrue(any(l.startswith("UR: 72 mg/dl | CR: 1,7 mg/dl | NA: 138") for l in linhas), linhas)

    def test_eletrolito_sem_serie(self):
        linhas, _ = labs.ler_laudo(LAUDO, ANTERIOR + ["NA: 140 | K: 4,1"])
        self.assertIn("UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12", linhas)

    def test_layout_desconhecido_avisa(self):
        linhas, avisos = labs.ler_laudo("página em branco")
        self.assertEqual(linhas, [])
        self.assertTrue(any("nenhum analito reconhecido" in a for a in avisos))

    def test_valor_repetido_diferente_avisa(self):
        _, avisos = labs.extrair("Potássio   4,8 mEq/L\nPotássio   5,9 mEq/L\n")
        self.assertTrue(any("K aparece com 4,8 e 5,9" in a for a in avisos))


class RevisaoDe21Out(unittest.TestCase):
    def test_seta_da_evolucao_anterior_nao_vira_maior_que(self):
        self.assertEqual(labs.anteriores(["HB: 11,2 -> 10,8 g/dl | PLAQ: 210.000 -> 180.000 /mm3", "PCR: < 5 mg/l"]),
                         {"HB": "10,8", "PLAQ": "180.000", "PCR": "< 5"})

    def test_seta_atual_da_evolucao_anterior_nao_vira_maior_que(self):  # "=>", a seta que o bloco escreve hoje
        self.assertEqual(labs.anteriores(["HB: 9,1 => 8,8 g/dl | PLAQ: 210.000 => 180.000 /mm3", "PCR: < 5 mg/l"]),
                         {"HB": "8,8", "PLAQ": "180.000", "PCR": "< 5"})
        linhas, _ = labs.ler_laudo("Hemoglobina: 12,0 g/dL\n", ["HB: 9,1 => 8,8 g/dl"])
        self.assertEqual(linhas, ["HB: 8,8 => 12,0 g/dl"])

    # docs/PENDENTE.md §2, conferido em 11/11/2026
    def test_resultado_em_texto_nao_vira_o_numero_da_referencia(self):
        valores, avisos = labs.extrair("Potássio      HEMOLISADO      3,5 a 5,1 mEq/L\n"
                                       "Creatinina:   Pendente   (0,6 a 1,2)\n"
                                       "Sódio   138 mEq/L\n")
        self.assertNotIn("K", valores)
        self.assertNotIn("CR", valores)
        self.assertEqual(valores["NA"], "138")
        self.assertTrue(any(a.startswith("lab: K ") and "HEMOLISADO" in a for a in avisos), avisos)
        self.assertTrue(any(a.startswith("lab: CR ") and "Pendente" in a for a in avisos), avisos)

    def test_decimal_com_ponto_nao_e_truncado(self):
        valores, _ = labs.extrair("Creatinina: 1.7 mg/dl\npH 7.31\nBE -2.5\nPlaquetas: 150.000 /mm3\n")
        self.assertEqual(valores["CR"], "1,7")
        self.assertEqual(valores["pH"], "7,31")
        self.assertEqual(valores["BE"], "-2,5")
        self.assertEqual(valores["PLAQ"], "150.000")  # ponto de milhar continua milhar

    def test_decimal_com_ponto_na_evolucao_anterior(self):
        self.assertEqual(labs.anteriores(["CR: 1.7 mg/dl"]), {"CR": "1,7"})

    def test_unidade_de_outra_escala_nao_sai_com_a_unidade_fixa(self):
        # o bloco escreve g/dl, /mm3 e mg/dl fixos: "16,2 x10³/µL" sairia "LEUCO: 16,2 /mm3" (1000× menor)
        valores, avisos = labs.extrair("Leucócitos: 16,2 x10³/µL\nHemoglobina: 108 g/L\nCreatinina: 150 µmol/L\n"
                                       "Plaquetas: 180 mil/mm3\nHematócrito: 32 %\nUréia: 72 mg/dL\n")
        for sigla in ("LEUCO", "HB", "CR", "PLAQ"):
            self.assertNotIn(sigla, valores)
            self.assertTrue(any(a.startswith(f"lab: {sigla} ") and "unidade" in a for a in avisos), (sigla, avisos))
        self.assertEqual((valores["HT"], valores["UR"]), ("32", "72"))


class Gasometria(unittest.TestCase):
    """05/12/2026: Na 126 e Hb 10,6 do gasômetro entraram como séricos no leito 04. Do bloco GASOMETRIA saem só 7."""
    GASO = """               GASOMETRIA STAT
               SERINGA                                                           Valores de Referência
               pH                              : 7,509
               pCO2                            : 43,0               mmHg         pH               7,35 - 7,45
               pO2                             : 83,1               mmHg
               Hct                             : 42                 %            SO2 (%)            95 - 98
               Na                              : 127                             K+ (mmol/L)       3,5 - 5,1
               K                               : 3,3                mmol/L       Cl-(mmol/L)        98 - 106
               Glu                             : 223                mg/dL
               Lac                             : 1,6                mmol/L
               CALCULADO
               HCO3                            : 34,5               mmol/L
               BE-ecf                          : 11,3               mmol/L
               BE-b                            : 10,9               mmol/L
               PO2/FIO2                        : 397,7              mm/Hg
               SO2%                            : 97,0
               Hb                              : 14,0               g/dL
               Data da Coleta: 04/12/2026 22:23:00
"""
    SORO = """               SODIO                           : 139,0              mmol/L
               POTASSIO                        : 3,5                mmol/L
               HEMOGLOBINA                     : 14,6               g/dL
               Data da Coleta: 04/12/2026 22:23:00
"""

    def test_so_os_sete_do_bloco(self):
        valores, avisos = labs.extrair(self.GASO)
        self.assertEqual(valores, {"pH": "7,509", "pCO2": "43,0", "pO2": "83,1", "Lactato": "1,6", "HCO3": "34,5",
                                   "BE": "11,3", "SatO2": "97,0", "GASO_COLETA": "04/12 22:23"})
        self.assertEqual(avisos, [])

    def test_soro_no_mesmo_laudo_sem_disputa(self):
        valores, avisos = labs.extrair(self.GASO + self.SORO)
        self.assertEqual((valores["NA"], valores["K"], valores["HB"]), ("139,0", "3,5", "14,6"))
        self.assertEqual(avisos, [])  # antes: "NA aparece com 127 e 139,0 — ficou o primeiro"

    def test_data_da_coleta_antes_dos_valores(self):  # outro layout: a data abre o bloco
        txt = ("GASOMETRIA ARTERIAL\nData da Coleta: 05/12/2026 00:34\nNa : 126 mmol/L\npH : 7,478\n"
               "HEMOGRAMA\nData da Coleta: 05/12/2026 00:34\nHEMOGLOBINA : 15,5 g/dL\n")
        valores, _ = labs.extrair(txt)
        self.assertEqual((valores.get("NA"), valores["pH"], valores["HB"]), (None, "7,478", "15,5"))
        self.assertEqual(valores["GASO_COLETA"], "05/12 00:34")

    def test_gasometria_citada_no_cabecalho_nao_abre_o_bloco(self):
        valores, _ = labs.extrair("Exames: HEMOGRAMA, GASOMETRIA\nHEMOGLOBINA : 15,5 g/dL\nSODIO : 139 mmol/L\n")
        self.assertEqual((valores["HB"], valores["NA"]), ("15,5", "139"))

    def test_linha_gaso_com_a_hora_da_coleta(self):  # 05/12/2026: "não tire essa porra"
        linhas, avisos = labs.ler_laudo(self.GASO)
        self.assertEqual(linhas, ["Gaso (04/12 22:23): pH 7,509 / pCO2 43,0 / pO2 83,1 / HCO3 34,5 / BE 11,3 / "
                                  "SatO2 97,0 / Lactato 1,6"])
        self.assertEqual(avisos, [])

    def test_sem_hora_no_laudo_sai_interrogacao_e_aviso(self):
        linhas, avisos = labs.ler_laudo("pH 7,31\nLactato 3,1\n")
        self.assertEqual(linhas, ["Gaso (?): pH 7,31 / Lactato 3,1"])
        self.assertTrue(any("sem a hora da coleta" in a for a in avisos), avisos)
        linhas, _ = labs.ler_laudo("GASOMETRIA\npH : 7,31\nData da Coleta: 05/12/2026\n")
        self.assertEqual(linhas, ["Gaso (05/12 ?): pH 7,31"])

    def test_anterior_le_a_linha_com_a_hora(self):
        self.assertEqual(labs.anteriores(["Gaso (04/12 22:23): pH 7,509 / pCO2 43,0"]), {"pH": "7,509", "pCO2": "43,0"})

    def test_exame_seguinte_com_data_no_fim_nao_some(self):  # revisão 20/12/2026: a Hb 10,2 sumia sem aviso
        txt = ("GASOMETRIA ARTERIAL\nData da Coleta: 05/12/2026 00:34\npH : 7,40\nHEMOGRAMA\nHEMOGLOBINA : 10,2\n"
               "Data da Coleta: 05/12/2026 06:00\n")
        valores, avisos = labs.extrair(txt)
        self.assertEqual((valores["pH"], valores["HB"], valores["GASO_COLETA"]), ("7,40", "10,2", "05/12 00:34"))
        self.assertEqual(avisos, [])

    def test_gasometria_na_lista_do_pedido_nao_engole_o_hemograma(self):
        txt = ("GASOMETRIA ARTERIAL, HEMOGRAMA\nHEMOGRAMA\nHEMOGLOBINA : 10,2\nData da Coleta: 05/12/2026 06:00\n"
               "GASOMETRIA ARTERIAL\npH : 7,40\nData da Coleta: 05/12/2026 00:34\n")
        valores, _ = labs.extrair(txt)
        self.assertEqual((valores["HB"], valores["pH"], valores["GASO_COLETA"]), ("10,2", "7,40", "05/12 00:34"))

    def test_coleta_unica_no_topo_vale_para_a_gaso(self):  # revisão 20/12/2026: saía "Gaso (?)" e sem Na/K do soro
        txt = ("Data da Coleta: 05/12/2026 00:34\nGASOMETRIA ARTERIAL\npH : 7,40\nSODIO : 126\nBIOQUIMICA\n"
               "SODIO : 139\nPOTASSIO : 4,1\n")
        valores, avisos = labs.extrair(txt)
        self.assertEqual((valores["pH"], valores["NA"], valores["K"], valores["GASO_COLETA"]),
                         ("7,40", "139", "4,1", "05/12 00:34"))
        self.assertTrue(any("topo do laudo" in a for a in avisos), avisos)
        self.assertFalse(any("ficaram de fora" in a for a in avisos), avisos)

    def test_data_antes_dos_valores_e_sem_titulo_seguinte_avisa(self):
        txt = ("GASOMETRIA ARTERIAL\nData da Coleta: 05/12/2026 00:34\npH : 7,40\nHEMOGLOBINA : 10,2\n"
               "Data da Coleta: 05/12/2026 06:00\n")
        _, avisos = labs.extrair(txt)
        self.assertTrue(any("ficaram de fora" in a and "HB" in a for a in avisos), avisos)

    def test_bloco_sem_data_no_fim_avisa_o_que_ficou_de_fora(self):
        _, avisos = labs.extrair("GASOMETRIA\npH : 7,40\nNa : 126\nSODIO : 139\n")
        self.assertTrue(any("sem \"Data da Coleta\"" in a and "NA" in a for a in avisos), avisos)


class Urina(unittest.TestCase):
    """05/12/2026, leito 12: o pH 5,5 e os leucócitos 37.000 do exame de urina entraram no laboratório."""

    def test_exame_de_urina_nao_entra(self):
        txt = ("HEMOGRAMA\n  Leucócitos ........:  6.800 /mm3\nData da Coleta: 05/12/2026 00:32:00\n"
               "               EXAME DE URINA\n  pH          :   5,5\n  Hemoglobina :   +\n  Leucócitos  :   37.000\n"
               "  Amostra    : Urina\nData da Coleta: 05/12/2026 00:32:00\n")
        valores, avisos = labs.extrair(txt)
        self.assertEqual(valores, {"LEUCO": "6.800"})
        self.assertEqual(avisos, [])


if __name__ == "__main__":
    unittest.main()
