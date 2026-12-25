# -*- coding: utf-8 -*-
"""Parser de laboratório (beta), com laudo fictício. Rodar: python3 -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import labs  # noqa: E402

LAUDO = (RAIZ / "tests" / "fixtures" / "laudo-ficticio.txt").read_text(encoding="utf-8")
ANTERIOR = ["HB: 11,2 g/dl | HT: 33 % | PLAQ: 210.000 /mm3", "LEUCO: 16.200 /mm3 (seg 80 % / bast 2 %)",
            "UR: 58 mg/dl", "CR: 1,3 mg/dl"]


class Labs(unittest.TestCase):
    def test_monta_secao_do_briefing_com_series(self):
        linhas, avisos = labs.ler_laudo(LAUDO, ANTERIOR)
        self.assertEqual(linhas, [
            "HB: 11,2 => 10,8 g/dl | HT: 33 => 32 % | PLAQ: 210.000 => 180.000 /mm3",
            "LEUCO: 16.200 => 18.400 /mm3 (seg 82% / bast 6%)",
            "UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl",
            "NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12",
            "Gaso arterial (01/01 05:40): pH 7,31 / pCO2 34 / pO2 78 / HCO3 17 / BE -8 / SatO2 94 / Lactato 3,1",
        ])
        self.assertEqual(avisos, [])

    def test_amostra_maquina_fica_fora(self):
        valores, _ = labs.extrair(LAUDO)
        self.assertEqual(valores["K"], "4,8")
        self.assertEqual(valores["NA"], "138")

    def test_sem_anterior_sem_seta(self):
        linhas, _ = labs.ler_laudo(LAUDO)
        self.assertIn("UR: 72 mg/dl | CR: 1,7 mg/dl", linhas)

    def test_eletrolito_sem_serie(self):
        linhas, _ = labs.ler_laudo(LAUDO, ANTERIOR + ["NA: 140 | K: 4,1"])
        self.assertIn("NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12", linhas)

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

    def test_anterior_num_argumento_so(self):  # as linhas coladas juntas no --anterior: parte dos valores sumia
        self.assertEqual(labs.anteriores(["\n".join(ANTERIOR)]), labs.anteriores(ANTERIOR))
        self.assertEqual(labs.anteriores(["Laboratório:\nHB: 9,1 => 8,8 g/dl\nOutros: PCR 90 / INR 1,2"]),
                         {"HB": "8,8", "PCR": "90", "INR": "1,2"})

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
        self.assertEqual(linhas, ["Gaso arterial (04/12 22:23): pH 7,509 / pCO2 43,0 / pO2 83,1 / HCO3 34,5 / BE 11,3 / "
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

    def test_anterior_le_a_linha_com_o_tipo(self):
        self.assertEqual(labs.anteriores(["Gaso arterial (04/12 22:23): pH 7,509 / pCO2 43,0"]),
                         {"pH": "7,509", "pCO2": "43,0"})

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

    def test_segunda_gaso_sem_data_nao_herda_a_hora_da_primeira(self):  # a hora sairia inventada
        venosa = "GASOMETRIA VENOSA\npH : 7,30\npO2 : 38\n"
        for arterial in ("GASOMETRIA ARTERIAL\npH : 7,40\npO2 : 90\nData da Coleta: 05/12/2026 00:34\n",
                         "GASOMETRIA ARTERIAL\nData da Coleta: 05/12/2026 00:34\npH : 7,40\npO2 : 90\n"):
            for topo in ("", "Data da Coleta: 04/12/2026 23:00\n"):  # data própria na 1ª: a do topo não vale para a 2ª
                with self.subTest(arterial=arterial, topo=topo):
                    linhas, avisos = labs.ler_laudo(topo + arterial + venosa)
                    self.assertEqual(linhas, ["Gaso arterial (05/12 00:34): pH 7,40 / pO2 90",
                                              "Gaso venosa (?): pH 7,30 / pO2 38"])
                    self.assertEqual(len(avisos), 1, avisos)
                    self.assertIn("sem a hora da coleta", avisos[0])

    def test_gaso_sem_data_nao_herda_a_hora_do_hemograma(self):
        linhas, avisos = labs.ler_laudo("HEMOGRAMA\nHEMOGLOBINA : 10,2\nData da Coleta: 05/12/2026 06:00\n"
                                        "GASOMETRIA ARTERIAL\npH : 7,40\n")
        self.assertEqual(linhas, ["HB: 10,2 g/dl", "Gaso arterial (?): pH 7,40"])
        self.assertTrue(any("sem a hora da coleta" in a for a in avisos), avisos)

    def test_coleta_unica_no_topo_vale_para_as_duas_gasometrias(self):
        linhas, avisos = labs.ler_laudo("Data da Coleta: 05/12/2026 00:34\nGASOMETRIA ARTERIAL\npH : 7,40\n"
                                        "GASOMETRIA VENOSA\npH : 7,30\n")
        self.assertEqual(linhas, ["Gaso arterial (05/12 00:34): pH 7,40", "Gaso venosa (05/12 00:34): pH 7,30"])
        self.assertEqual(sum("topo do laudo" in a for a in avisos), 2, avisos)

    def test_data_antes_dos_valores_e_sem_titulo_seguinte_avisa(self):
        txt = ("GASOMETRIA ARTERIAL\nData da Coleta: 05/12/2026 00:34\npH : 7,40\nHEMOGLOBINA : 10,2\n"
               "Data da Coleta: 05/12/2026 06:00\n")
        _, avisos = labs.extrair(txt)
        self.assertTrue(any("ficaram de fora" in a and "HB" in a for a in avisos), avisos)

    def test_bloco_sem_data_no_fim_avisa_o_que_ficou_de_fora(self):
        _, avisos = labs.extrair("GASOMETRIA\npH : 7,40\nNa : 126\nSODIO : 139\n")
        self.assertTrue(any("sem \"Data da Coleta\"" in a and "NA" in a for a in avisos), avisos)


class TipoDaGaso(unittest.TestCase):
    """Gaso arterial ou venosa: o título do laudo decide; sem título, pO2 > 60 mmHg é arterial."""

    @staticmethod
    def laudo(titulo, ph, po2="", coleta="05/12/2026 00:34", lactato=""):
        return (f"{titulo}\npH : {ph}\n" + (f"pO2 : {po2} mmHg\n" if po2 else "")
                + (f"Lac : {lactato} mmol/L\n" if lactato else "") + f"Data da Coleta: {coleta}\n")

    def test_o_titulo_do_laudo_vale_sobre_a_po2(self):
        self.assertEqual(labs.ler_laudo(self.laudo("GASOMETRIA VENOSA", "7,31", "72,0")),
                         (["Gaso venosa (05/12 00:34): pH 7,31 / pO2 72,0"], []))
        self.assertEqual(labs.ler_laudo(self.laudo("GASOMETRIA ARTERIAL", "7,31", "55,0")),
                         (["Gaso arterial (05/12 00:34): pH 7,31 / pO2 55,0"], []))

    def test_sem_tipo_no_titulo_po2_acima_de_60_e_arterial(self):
        self.assertEqual(labs.ler_laudo(self.laudo("GASOMETRIA STAT", "7,31", "60,1")),
                         (["Gaso arterial (05/12 00:34): pH 7,31 / pO2 60,1"], []))

    def test_sem_tipo_no_titulo_po2_ate_60_e_venosa_com_aviso(self):
        linhas, avisos = labs.ler_laudo(self.laudo("GASOMETRIA STAT", "7,31", "60,0"))
        self.assertEqual(linhas, ["Gaso venosa (05/12 00:34): pH 7,31 / pO2 60,0"])
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn("venosa", avisos[0])
        self.assertIn("05/12 00:34", avisos[0])

    def test_sem_tipo_e_sem_po2_sai_sem_o_tipo_com_aviso(self):
        linhas, avisos = labs.ler_laudo(self.laudo("GASOMETRIA", "7,31"))
        self.assertEqual(linhas, ["Gaso (05/12 00:34): pH 7,31"])
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn("sem pO2", avisos[0])

    def test_titulo_com_a_faixa_arterial_e_venosa_ao_lado_nao_da_o_tipo(self):
        linhas, _ = labs.ler_laudo(self.laudo("GASOMETRIA STAT          Arterial    Venoso", "7,31", "40,0"))
        self.assertEqual(linhas, ["Gaso venosa (05/12 00:34): pH 7,31 / pO2 40,0"])

    def test_duas_gasometrias_uma_linha_cada_na_ordem_da_coleta(self):
        txt = (self.laudo("GASOMETRIA VENOSA", "7,28", "38,0", "01/01/2026 06:00")
               + self.laudo("GASOMETRIA ARTERIAL", "7,40", "90,0", "31/12/2025 22:00", "1,6"))
        linhas, avisos = labs.ler_laudo(txt)
        self.assertEqual(linhas, ["Gaso arterial (31/12 22:00): pH 7,40 / pO2 90,0 / Lactato 1,6",
                                  "Gaso venosa (01/01 06:00): pH 7,28 / pO2 38,0"])
        self.assertEqual(avisos, [])

    def test_valor_repetido_diferente_na_mesma_gasometria_avisa(self):
        linhas, avisos = labs.ler_laudo("GASOMETRIA ARTERIAL\npH : 7,40\npH : 7,20\nData da Coleta: 05/12/2026 00:34\n")
        self.assertEqual(linhas, ["Gaso arterial (05/12 00:34): pH 7,40"])
        self.assertTrue(any("pH aparece com 7,40 e 7,20" in a for a in avisos), avisos)

    def test_lactato_serico_avulso_vai_para_outros(self):
        self.assertEqual(labs.ler_laudo("LACTATO : 2,1 mmol/L\n"), (["Outros: Lactato 2,1"], []))

    def test_lactato_serico_nao_disputa_com_o_da_gasometria(self):
        txt = self.laudo("GASOMETRIA ARTERIAL", "7,40", "90,0", lactato="1,6") + "LACTATO : 2,1 mmol/L\n"
        linhas, avisos = labs.ler_laudo(txt, ["Gaso arterial (04/12 05:00): pH 7,30 / Lactato 4,0"])
        self.assertEqual(linhas, ["Gaso arterial (05/12 00:34): pH 7,40 / pO2 90,0 / Lactato 1,6",
                                  "Outros: Lactato 2,1"])
        self.assertEqual(avisos, [])

    def test_item_de_gaso_fora_do_bloco_vira_aviso(self):  # ex.: bicarbonato do soro
        linhas, avisos = labs.ler_laudo(self.laudo("GASOMETRIA ARTERIAL", "7,40", "90,0") + "BICARBONATO : 22,0 mEq/L\n")
        self.assertEqual(linhas, ["Gaso arterial (05/12 00:34): pH 7,40 / pO2 90,0"])
        self.assertTrue(any("HCO3 22,0" in a and "fora do bloco" in a for a in avisos), avisos)

    def test_bicarbonato_e_lactato_do_soro_nao_abrem_linha_de_gasometria(self):
        linhas, avisos = labs.ler_laudo("BICARBONATO : 22\nLACTATO : 2,1\nData da Coleta: 05/12/2026 06:00\n")
        self.assertEqual(linhas, ["Outros: Lactato 2,1"])
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn("HCO3 22 fora do bloco GASOMETRIA", avisos[0])

    def test_gasometria_sem_titulo_pede_ph_pco2_ou_po2(self):
        for item, linha in (("pH : 7,31", "Gaso (?): pH 7,31 / HCO3 22 / Lactato 2,1"),
                            ("pCO2 : 34", "Gaso (?): pCO2 34 / HCO3 22 / Lactato 2,1"),
                            ("pO2 : 78", "Gaso arterial (?): pO2 78 / HCO3 22 / Lactato 2,1")):
            with self.subTest(item=item):
                self.assertEqual(labs.ler_laudo(item + "\nHCO3 : 22\nLac : 2,1\n")[0], [linha])


class Outros(unittest.TestCase):
    def test_serie_quando_ha_valor_anterior(self):
        linhas, _ = labs.ler_laudo("PCR : 80,0 mg/L\nINR : 1,10\n", ["Outros: PCR 150,0 => 120,0 / Troponina 0,05"])
        self.assertEqual(linhas, ["Outros: PCR 120,0 => 80,0 / INR 1,10"])

    def test_anterior_le_o_primeiro_exame_da_linha(self):
        self.assertEqual(labs.anteriores(["Outros: PCR 150,0 => 120,0 / INR 1,20 / Lactato 2,1"]),
                         {"PCR": "120,0", "INR": "1,20", "Lactato": "2,1"})


    def test_ttpa_com_a_unidade_e_sem_zero_a_direita(self):  # os nomes do laudo, como no montar_resposta.js
        for nome in ("TTPA", "Tempo de Tromboplastina Parcial Ativado", "Parcial Ativado"):
            with self.subTest(nome):
                self.assertEqual(labs.ler_laudo(f"INR : 1,00\n{nome}   26,00 seg.\n", ["Outros: INR 1,00 / TTPA 25,90 s"]),
                                 (["Outros: INR 1,00 => 1,00 / TTPA 25,9 => 26 s"], []))

    def test_ttpa_com_os_dois_nomes_no_laudo_e_um_exame(self):
        laudo = "TEMPO DE TROMBOPLASTINA PARCIAL\nTempo de Tromboplastina Parcial Ativado   26,0 seg.\nTTPA   26,00 s\nRelação   0,9\n"
        self.assertEqual(labs.ler_laudo(laudo), (["Outros: TTPA 26 s"], []))

    def test_ttpa_depois_da_gasometria_nao_se_perde(self):  # o título do exame fecha o bloco do gasômetro
        for titulo in ("TTPA", "TEMPO DE TROMBOPLASTINA PARCIAL", "TEMPO DE TROMBOPLASTINA PARCIAL ATIVADO"):
            with self.subTest(titulo):
                linhas, _ = labs.ler_laudo(f"GASOMETRIA ARTERIAL\npH   7,31\n{titulo}\nParcial Ativado   26,0 seg.\n")
                self.assertIn("Outros: TTPA 26 s", linhas)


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
