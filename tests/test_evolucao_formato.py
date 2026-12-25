# -*- coding: utf-8 -*-
"""Texto da evolução (05/12/2026, "melhore a formatação"): gaso com os 7 itens, decimais, exame, plano e Sup O2.
Rodar: python3 -m unittest discover -s tests"""
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import evolucao as M  # noqa: E402


def secao(r, qual):
    """Linhas da seção pelo id ("vitais", "laboratorio"…); [] se ela não saiu."""
    return next((linhas for i, _, linhas in r["secoes"] if i == qual), [])


def lab(*linhas):
    """(linhas do Laboratório, avisos) como a evolução imprime."""
    return M.laboratorio_limpo(list(linhas))


class Gaso(unittest.TestCase):
    def test_so_os_sete_na_ordem_do_briefing(self):
        # P/F e glicose do gasômetro ficam de fora
        linha = ("Gaso (05/12 00:34): pH 7,478 / pCO2 35,5 / pO2 56,4 / HCO3 26,5 / BE 2,8 / Lactato 1,7 / "
                 "SatO2 91,1 % / pO2/FiO2 270 / Glicose 102")
        self.assertEqual(M.lab_limpo(linha), "Gaso venosa (05/12 00:34): pH 7,478 / pCO2 35,5 / pO2 56,4 / "
                                             "HCO3 26,5 / BE 2,8 / SatO2 91,1 % / Lactato 1,7")

    def test_eletrolitos_e_hb_do_gasometro_saem(self):
        linha = "Gaso: pH 7,35 / pCO2 40 / pO2 80 / Na 126 / K 3,1 / Hb 10,6 / Hct 31 / BE-ecf -2,0 / SO2% 95 / Lac 2,1"
        self.assertEqual(M.lab_limpo(linha), "Gaso arterial: pH 7,35 / pCO2 40 / pO2 80 / BE -2,0 / SatO2 95 / "
                                             "Lactato 2,1")

    def test_ja_limpa_nao_muda(self):
        linha = "Gaso arterial (05/12 00:34): pH 7,40 / pCO2 40 / pO2 90 / HCO3 24 / BE 0 / SatO2 97 % / Lactato 1,0"
        self.assertEqual(M.lab_limpo(linha), linha)

    def test_a_hora_da_coleta_nunca_sai_do_rotulo(self):  # 05/12/2026: "não tire essa porra"
        for rotulo, sai in (("Gaso (05/12 00:34):", "Gaso (05/12 00:34):"), ("Gaso (?):", "Gaso (?):"),
                            ("Gaso A (05/12 00:34):", "Gaso arterial (05/12 00:34):"),
                            ("Gaso (05/12 ?):", "Gaso (05/12 ?):")):
            self.assertEqual(M.lab_limpo(f"{rotulo} pH 7,31 / Na 126 / Lac 3,1"), f"{sai} pH 7,31 / Lactato 3,1")

    def test_coleta_fora_dos_parenteses_fica_inteira(self):
        self.assertEqual(M.lab_limpo("Gaso arterial 05/12 00:34: pH 7,31 / Na 126"), "Gaso arterial 05/12 00:34: pH 7,31")

    def test_o_tipo_do_laudo_vale(self):
        for rotulo, tipo in (("Gaso A", "arterial"), ("GasoA", "arterial"), ("gaso arterial", "arterial"),
                             ("Gasometria arterial", "arterial"), ("Gaso V", "venosa"), ("Gaso venosa", "venosa"),
                             ("GASOMETRIA VENOSA", "venosa"), ("Gaso art", "arterial"), ("Gaso art.", "arterial"),
                             ("Gaso ven", "venosa"), ("GASO VEN.", "venosa"), ("Gasometria venoso", "venosa"),
                             ("Gaso - venosa", "venosa"), ("Gaso – arterial", "arterial"), ("Gaso — ven.", "venosa")):
            for po2 in ("pO2 40", "pO2 90", "HCO3 20"):  # com título, o pO2 não muda o tipo
                with self.subTest(rotulo=rotulo, po2=po2):
                    self.assertEqual(lab(f"{rotulo} (05/12 00:34): pH 7,31 / {po2}"),
                                     ([f"Gaso {tipo} (05/12 00:34): pH 7,31 / {po2}"], []))

    def test_tipo_fora_da_forma_nao_vira_o_do_po2(self):
        for rotulo in ("Gaso cateter venoso (05/12 00:34)", "Gaso (venosa 05/12 00:34)", "Gaso amostra V (05/12 00:34)",
                       "Gaso central, ven. (05/12 00:34)"):
            with self.subTest(rotulo=rotulo):
                linhas, avisos = lab(f"{rotulo}: pH 7,31 / pO2 70")
                self.assertEqual(linhas, [f"{rotulo}: pH 7,31 / pO2 70"])
                self.assertEqual(len(avisos), 1)
                self.assertIn("conferir se é arterial ou venosa", avisos[0])

    def test_dois_tipos_com_barra_ficam_como_vieram(self):  # saía "Gaso arterial /V (05/12 00:34)", sem aviso
        for rotulo, sai in (("Gaso A/V", "Gaso A/V"), ("Gaso V / A", "Gaso V / A"), ("Gaso art./ven.", "Gaso art./ven."),
                            ("Gasometria arterial/venosa", "Gaso arterial/venosa"), ("GasoA/V", "Gaso A/V")):
            with self.subTest(rotulo=rotulo):
                linhas, avisos = lab(f"{rotulo} (05/12 00:34): pH 7,31 / pO2 90 / Na 126")
                self.assertEqual(linhas, [f"{sai} (05/12 00:34): pH 7,31 / pO2 90"])
                self.assertEqual(len(avisos), 1)
                self.assertIn("conferir se é arterial ou venosa", avisos[0])

    def test_texto_livre_sem_tipo_segue_pelo_po2(self):
        self.assertEqual(lab("Gaso UTI 2 (05/12 00:34): pH 7,31 / pO2 70"),
                         (["Gaso arterial UTI 2 (05/12 00:34): pH 7,31 / pO2 70"], []))

    def test_sem_o_tipo_decide_o_po2(self):
        self.assertEqual(lab("Gaso (05/12 00:34): pH 7,31 / pO2 60,1"),
                         (["Gaso arterial (05/12 00:34): pH 7,31 / pO2 60,1"], []))
        linhas, avisos = lab("Gaso (05/12 00:34): pH 7,31 / pO2 60")
        self.assertEqual(linhas, ["Gaso venosa (05/12 00:34): pH 7,31 / pO2 60"])
        self.assertEqual(len(avisos), 1)
        self.assertIn("Gaso (05/12 00:34)", avisos[0])
        self.assertIn("venosa", avisos[0])

    def test_sem_tipo_e_sem_po2_avisa(self):
        for itens in ("pH 7,31 / HCO3 17", "pH 7,31 / pO2 ?"):
            with self.subTest(itens=itens):
                linhas, avisos = lab(f"Gaso (05/12 00:34): {itens}")
                self.assertEqual(linhas, [f"Gaso (05/12 00:34): {itens}"])
                self.assertEqual(len(avisos), 1)
                self.assertIn("sem o tipo", avisos[0])

    def test_o_aviso_chega_ao_conferir(self):
        r = M.compute_leito({"leito": "1", "nome": "X", "laboratorio": ["Gaso (05/12 00:34): pH 7,31 / pO2 40"]})
        self.assertEqual(secao(r, "laboratorio"), ["Gaso venosa (05/12 00:34): pH 7,31 / pO2 40"])
        self.assertTrue(any(a.startswith("Gaso (05/12 00:34)") for a in r["avisos"]), r["avisos"])

    def test_item_com_dois_pontos(self):  # revisão 20/12/2026: "pCO2: 34" sumia e o Na ficava
        self.assertEqual(M.lab_limpo("Gaso (05/12 00:34): pH 7,31 / pCO2: 34 / Na 126"),
                         "Gaso (05/12 00:34): pH 7,31 / pCO2 34")
        self.assertEqual(M.lab_limpo("Gaso (05/12 00:34): pH: 7,31 / pCO2: 34 / Na: 126"),
                         "Gaso (05/12 00:34): pH 7,31 / pCO2 34")

    def test_rotulo_gasometria_e_maiusculo(self):  # revisão 20/12/2026: Na e K do gasômetro passavam
        self.assertEqual(M.lab_limpo("Gasometria arterial (05/12 00:34): pH 7,31 / Na 126 / K 3,1"),
                         "Gaso arterial (05/12 00:34): pH 7,31")
        self.assertEqual(M.lab_limpo("GASO (05/12 00:34): pH 7,31 / Na 126"), "Gaso (05/12 00:34): pH 7,31")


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


class Linhas(unittest.TestCase):
    def test_eletrolitos_na_linha_de_baixo(self):
        self.assertEqual(lab("UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12")[0],
                         ["UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl", "NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12"])

    def test_linha_que_ja_vem_separada_nao_muda(self):
        linhas = ["HB: 9 g/dl | HT: 28 %", "UR: 58 mg/dl | CR: 1,3 mg/dl", "NA: 138 | K: 4,8"]
        self.assertEqual(lab(*linhas), (linhas, []))

    def test_eletrolito_sai_so_com_o_valor_atual(self):
        for linha, sai in (("NA: 140 => 138 | K: 5,0 | MG: 2,0 | CAI: 1,1 | P: 5,5",
                            "NA: 138 | K: 5,0 | MG: 2,0 | CAI: 1,1 | P: 5,5"),
                           ("NA: 142 => 140 => 138 mEq/l | K: 3,90 => 4,00", "NA: 138 mEq/l | K: 4,0"),
                           ("NA: 140 -> 138 | K: 3,1 > 3,4", "NA: 138 | K: 3,4"),
                           ("K: 5,1 => ?", "K: ?"),  # o anterior não passa por atual
                           ("K: 5,1 => > 9", "K: > 9")):
            with self.subTest(linha):
                self.assertEqual(lab(linha), ([sai], []))

    def test_serie_do_eletrolito_na_linha_de_ur_e_cr(self):
        self.assertEqual(lab("UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 140 => 138 | K: 4,8")[0],
                         ["UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl", "NA: 138 | K: 4,8"])

    def test_leuco_com_o_percentual_colado(self):
        self.assertEqual(lab("LEUCO: 16.200 => 18.400 /mm3 (seg 82 % / bast 6 %)")[0],
                         ["LEUCO: 16.200 => 18.400 /mm3 (seg 82% / bast 6%)"])

    def test_de_novo_da_o_mesmo_texto(self):
        cru = ["HT: 33 => 32 %", "LEUCO: 9.000 /mm3 (seg 82 % / bast 6 %)", "UR: 58 | CR: 1,30 mg/dl | K: 4,0",
               "Gaso (01/01 05:40): pH 7,31 / pO2 78", "Gaso V (01/01 06:00): pH 7,30 / pO2 38",
               "Gaso (01/01 07:00): pH 7,30 / pO2 38", "Gaso (01/01 08:00): pH 7,30"]
        uma = lab(*cru)[0]
        self.assertEqual(lab(*uma)[0], uma)
        self.assertEqual(len(uma), 8)


class Exame(unittest.TestCase):
    def test_espacos_barras_e_ponto(self):
        self.assertEqual(M.exame_limpo("- ACV:  RCR em 2T,\tBCNF sem sopros//Perfusão periférica preservada"),
                         "- ACV: RCR em 2T, BCNF sem sopros // Perfusão periférica preservada.")

    def test_rotulo_como_ele_escreveu(self):
        self.assertEqual(M.exame_limpo("Neurológico: ECG 15, sem déficits focais."),
                         "Neurológico: ECG 15, sem déficits focais.")


class Plano(unittest.TestCase):
    def test_duas_ordens_na_linha_do_tema_viram_topicos(self):
        self.assertEqual(M.conduta_limpa(["2. Neuropsíquico: medidas para delirium; estímulo à sedestação."]),
                         ["2. Neuropsíquico:", "- Medidas para delirium;", "- Estímulo à sedestação."])

    def test_ponto_e_virgula_entre_parenteses_no_tema(self):
        self.assertEqual(M.conduta_limpa(["3. Resp (VM; PSV): desmamar; gasometria."]),
                         ["3. Resp (VM; PSV):", "- Desmamar;", "- Gasometria."])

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


class Subitem(unittest.TestCase):
    """"=>" é subitem da linha de cima: sem número e com três espaços."""

    def test_no_plano(self):
        self.assertEqual(M.conduta_limpa(["1. Infeccioso:", "- Colher hemoculturas;", "=> Se febre: trocar ATB; TC.",
                                          "2. Renal: diurese."]),
                         ["1. Infeccioso:", "- Colher hemoculturas;", "   => Se febre: trocar ATB; TC.",
                          "2. Renal: diurese."])

    def test_no_meio_do_item_do_plano(self):  # a contingência escrita depois de ";" saía como ordem, "- => se b"
        for linha, sai in (
                ("2. Infecto: a; => se b: c; d.", ["2. Infecto:", "- A;", "   => se b: c;", "- D."]),
                ("2. Infecto: a; d; => se b: c.", ["2. Infecto:", "- A;", "- D;", "   => se b: c."]),
                ("- a; => se b: c; d.", ["- A;", "   => se b: c;", "- D."]),
                ("- a; => se b (c; d);", ["- A;", "   => se b (c; d);"])):
            with self.subTest(linha=linha):
                self.assertEqual(M.conduta_limpa([linha]), sai)
                self.assertEqual(M.conduta_limpa(sai), sai)

    def test_uma_ordem_com_contingencia_fica_na_linha_do_tema(self):
        sai = ["2. Infecto: colher culturas;", "   => se febre: trocar ATB."]
        self.assertEqual(M.conduta_limpa(["2. Infecto: colher culturas; => se febre: trocar ATB."]), sai)
        self.assertEqual(M.conduta_limpa(sai), sai)

    def test_item_sem_tema_nao_parte_na_contingencia(self):  # "se febre:" virava o tema do item
        l = "2. Colher culturas; => se febre: trocar ATB; TC."
        self.assertEqual(M.conduta_limpa([l]), [l])

    def test_linha_vazia_nao_ganha_numero(self):
        r = M.compute_leito({"leito": "1", "nome": "X", "impressao": "Sepse.\n\nHAS.\n"})
        self.assertEqual(secao(r, "impressao"), ["1. Sepse.", "2. HAS."])

    def test_na_impressao(self):
        r = M.compute_leito({"leito": "1", "nome": "X", "impressao": ["Sepse: em melhora.", "=> PCR 200 => 90", "HAS."]})
        self.assertEqual(secao(r, "impressao"), ["1. Sepse: em melhora.", "   => PCR 200 => 90", "2. HAS."])


class Bloco(unittest.TestCase):
    LEITO = {"leito": "04", "nome": "TESTE", "vitais": {"SpO2": [98, 90], "Dx": [174, 80]},
             "laboratorio": ["HB: 14,60 => 15,50 g/dl"], "impressao": ["SARA."], "conduta": ["1. Resp: CNAF."]}
    CORPO = {"idade_sexo": "60M", "peso_kg": 70, "altura_cm": 172}  # com altura e sexo, a VM leva o VC alvo

    def test_vni_em_linha_propria(self):
        r = M.compute_leito(dict(self.LEITO, sup_o2="CNAF FiO2 40 % · VNI às 11 e 17 h"), {"janela": "24 h"})
        bloco = secao(r, "vitais")
        self.assertIn("Sup O2: CNAF FiO2 40 % · VNI às 11 e 17 h", bloco)
        self.assertFalse(any(l.startswith("SpO2") and "(" in l for l in bloco))

    def test_alto_fluxo_em_linha_propria(self):
        for sup in ("CNAF 50 L/min FiO2 40%", "cateter nasal de alto fluxo 40 L/min, FiO2 35%", "HFNC 30 L/min",
                    "Alto-fluxo 40 L/min FiO2 40%"):
            for vitais in (self.LEITO["vitais"], {"SpO2": [98, 90]}):  # com e sem Dx
                with self.subTest(sup=sup):
                    bloco = secao(M.compute_leito(dict(self.LEITO, vitais=vitais, sup_o2=sup)), "vitais")
                    self.assertEqual((bloco[0], bloco[-1]), ("SpO2: 98 - 90 % [1x < 92]", f"Sup O2: {sup}"))

    def test_cateter_continua_entre_parenteses(self):
        r = M.compute_leito(dict(self.LEITO, sup_o2="cateter O2 2 l/min"), {"janela": "24 h"})
        self.assertTrue(any(l.startswith("SpO2") and "(cateter O2 2 l/min)" in l for l in secao(r, "vitais")))

    def test_suporte_ventilatorio_em_linha_propria(self):
        for sup, vm in (("VMI por TOT, PCV, PEEP 8", True), ("TOT, PCV, PEEP 8, FiO2 40%", True), ("PSV por TQT", True),
                        ("VCV, VC 420, PEEP 8", True), ("SIMV, PEEP 6", True), ("VMNI PEEP 8 FiO2 40%", False),
                        ("APRV por TQT", True),
                        ("PRVC, VC 400, PEEP 8", True), ("ventilação mecânica, PEEP 8", True),
                        ("ventilador, PEEP 8, FiO2 40%", True), ("VM em PSV, teste de ventilação espontânea", True),
                        ("extubado e reintubado, IOT, PEEP 8", True), ("PCV por TOT, sem VNI", True),
                        ("extubado hoje, VNI em PSV 8", False), ("VNI em PSV 10, PEEP 6", False), ("BiPAP PCV 14 x 6", False),
                        ("ventilação não invasiva, PEEP 6", False)):
            with self.subTest(sup):
                bloco = secao(M.compute_leito(dict(self.LEITO, sup_o2=sup)), "vitais")
                self.assertEqual((bloco[0], bloco[-1]), ("SpO2: 98 - 90 % [1x < 92]", f"Sup O2: {sup}"))
                self.assertEqual(M.suporte.eh_vm(sup), vm)  # só a VM leva o peso predito e o VC alvo

    def test_lista_do_suporte_atual(self):  # a mesma lista que a página de extração cumpre (test_pagina.py)
        casos = json.loads((RAIZ / "tests" / "fixtures" / "suporte-casos.json").read_text(encoding="utf-8"))
        for caso in casos:
            sup = caso["texto"]
            with self.subTest(sup):
                self.assertEqual((M.suporte.eh_vm(sup), M.suporte.linha_propria(sup)), (caso["vm"], caso["linha_propria"]))

    def test_duvida_ou_verbo_negado_nao_muda_a_situacao(self):  # o outro lado das formas novas da lista
        for sup in ("IOT 28/12? extubado 30/12, cateter 2 L/min", "IOT 28/12 (?) extubado 30/12, cateter 2 L/min",
                    "extubado 27/12 em cateter, não tendo que reintubar",
                    "extubado 27/12 em VNI, optou-se, então, por não reintubar",
                    "extubado 27/12 em VNI, optou-se, se piora, por reintubar",
                    "extubado 27/12 em cateter, necessidade de reintubar se piora"):
            with self.subTest(sup):
                self.assertFalse(M.suporte.eh_vm(sup))

    def test_condicao_de_outra_conduta_nao_tira_o_tubo(self):  # o outro lado do plano escrito depois do tubo
        for sup in ("VNI, se necessário durante o dia, VM à noite", "aguardando em VM", "desmame programado em VM",
                    "VNI de dia, VM, se piora, prona", "VNI de dia, VM, se dessaturar aumentar PEEP",
                    "VNI de dia, VM, se TRE ok", "se mantém bem acoplado e confortável, VM"):
            with self.subTest(sup):
                self.assertTrue(M.suporte.eh_vm(sup))

    def test_so_ar_ambiente_sai_aa(self):
        for sup in ("Ar ambiente", "ar ambiente.", "em ar ambiente", "AA", "ventilação espontânea em ar ambiente",
                    "ventilando espontaneamente em ar ambiente (AA)", "respirando em AA"):
            with self.subTest(sup):
                r = M.compute_leito(dict(self.LEITO, sup_o2=sup, **self.CORPO))
                self.assertEqual(secao(r, "vitais")[0], "SpO2: 98 - 90 % (AA) [1x < 92]")
                self.assertFalse(any(l.startswith("Sup O2") for l in secao(r, "vitais")))
                self.assertIsNone(r["vc"])

    def test_sem_vm_o_suporte_fica_no_spo2_e_sem_vc(self):
        for sup in ("extubado hoje, cateter O2 2 L/min (saiu de IOT)", "cateter O2 2 L/min, saiu da VM ontem",
                    "cateter O2 2 L/min, IOT de 28/12 a 30/12", "ventilação espontânea com máscara de Venturi 50%",
                    "máscara 5 L/min, IOT prévia", "extubado, ar ambiente", "cateter 3 L/min, sem indicação de IOT",
                    "máscara 5 L/min após 5 dias de VM", "cateter O2 2 L/min, retirado do ventilador",
                    "cateter O2 2 L/min, desmamado da VNI"):
            with self.subTest(sup):
                r = M.compute_leito(dict(self.LEITO, sup_o2=sup, **self.CORPO))
                self.assertEqual(secao(r, "vitais")[0], f"SpO2: 98 - 90 % ({sup}) [1x < 92]")
                self.assertFalse(any(l.startswith("Sup O2") for l in secao(r, "vitais")))
                self.assertIsNone(r["vc"])

    def test_vm_atual_com_passado_no_texto_continua_vm(self):
        for sup in ("PCV por TQT, extubado em 28/12", "VM em PCV após IOT", "TOT, PCV, saiu da VNI",
                    "não extubado, IOT", "IOT 28/12, PEEP 8"):
            with self.subTest(sup):
                r = M.compute_leito(dict(self.LEITO, sup_o2=sup, **self.CORPO))
                self.assertEqual(secao(r, "vitais")[-1], f"Sup O2: {sup}")
                self.assertIsNotNone(r["vc"])

    def test_extubacao_negada_futura_ou_desfeita_continua_vm(self):
        for sup in ("IOT, sem condições de ser extubado", "IOT FiO2 30%, ainda não foi extubado",
                    "TOT, aguardando ser extubado", "IOT PEEP 8, será extubado amanhã",
                    "TOT, será extubado amanhã para cateter", "IOT, não foi extubado para VNI",
                    "extubado 28/12; IOT novamente hoje", "extubado 28/12, voltou para IOT",
                    "extubado dia 28, nova intubação, IOT", "extubado 28/12 em cateter, voltou para IOT",
                    "extubado 28/12, falha da VNI, IOT PEEP 8", "extubado ontem em VNI, reentubado, TOT",
                    "não desmamado do ventilador", "TQT, não retirado da ventilação mecânica", "ainda não saiu da VM",
                    "não foi desconectado do ventilador", "sem condições de ser desmamado da VM"):
            with self.subTest(sup):
                r = M.compute_leito(dict(self.LEITO, sup_o2=sup, **self.CORPO))
                self.assertEqual(secao(r, "vitais")[-1], f"Sup O2: {sup}")
                self.assertIsNotNone(r["vc"])

    def test_extubado_com_o_suporte_novo_nao_e_vm(self):
        for sup in ("extubado hoje, IOT por 5 dias, máscara de Venturi 50%", "IOT 28/12, extubado 30/12, cateter 2 L/min",
                    "TOT até ontem, extubado, macronebulização 5 L/min", "extubado, IOT por 3 dias, AA",
                    "não tolerou VNI, extubado de IOT, cateter 3 L/min"):
            with self.subTest(sup):
                self.assertFalse(M.suporte.eh_vm(sup))

    def test_de_volta_ao_tubo_e_vm(self):  # vale a última situação do texto, escrita de qualquer forma
        for sup in ("extubado 27/12 em VNI, re-IOT 28/12", "extubado 27/12 em cateter, reIOT",
                    "extubado 27/12 em cateter, IOT desde 28/12", "extubado 27/12 em cateter, necessitou de nova TOT",
                    "extubado 27/12 em VNI, necessitou de IOT", "extubado 27/12 em VNI, evoluiu com necessidade de IOT",
                    "extubado 27/12 em cateter, reintubado", "extubado 27/12 em VNI, re-intubado 28/12",
                    "extubado 27/12 em cateter, reintubação 28/12", "extubado 27/12 em VNI, intubado novamente",
                    "extubado 27/12 em VNI, intubado 28/12", "extubado 27/12 em cateter, nova IOT 28/12",
                    "extubado 27/12 em cateter, retornou à VM", "saiu da VM 27/12 em cateter, voltou para o ventilador",
                    "extubado 27/12, PCV por TOT, cateter venoso central", "extubado 27/12 em VNI, IOT há 2 dias",
                    "reintubado 28/12 (extubado 27/12 em cateter)", "VM desde 28/12 (extubado 27/12)",
                    "extubado 27/12, novo tubo 28/12", "IOT 01/01, extubado 31/12 em VNI",
                    "extubado 27/12, reintubado 28/12, VNI suspensa", "TOT 28/12, extubado da IOT 30/12, reintubado 31/12",
                    # o que vem depois do tubo: o suporte que falhou e o cateter que é dispositivo
                    "extubado 27/12 em VNI, IOT 28/12 por falha da VNI",
                    "extubado 27/12 em cateter, IOT 28/12, falha de máscara",
                    "extubado ontem em VNI, IOT hoje por falha da VNI", "extubado em VNI, IOT hoje por falha da VNI",
                    "extubado hoje em VNI, IOT hoje por falha da VNI", "extubado 27/12, IOT 28/12 após falha de CNAF",
                    "extubado 27/12 em VNI, IOT 28/12, PCV, cateter de PiCCO", "extubado 27/12, IOT, PCV, cateter de PiCCO",
                    "extubado em VNI, IOT por intolerância à VNI", "extubado 27/12, IOT, PCV, cateter de aspiração",
                    # tubo com data posterior à da saída, com qualquer resto
                    "extubado 27/12 em VNI, IOT 28/12, VNI suspensa",
                    "extubado (27/12) em VNI, IOT (28/12), máscara reservada",
                    "extubado 27/12 em VNI, 28/12: IOT, VNI suspensa",
                    "27/12 extubado em VNI; em 28/12, IOT, VNI suspensa",
                    "extubado 31/12 em VNI, IOT 01/01, VNI suspensa", "extubado 27/12 em VNI, IOT hoje, VNI suspensa",
                    "extubado 27/12 em VNI, evoluiu para intubação 28/12",
                    # o tubo citado antes da saída que o motivou
                    *(f"{volta} {depois} {saida}{data}" for volta in ("re-IOT", "IOT", "reintubado", "reintubação",
                                                                     "necessitou de IOT", "IOT desde 28/12")
                      for depois, saida in (("após", "extubação"), ("após a", "extubação"), ("pós", "extubação"),
                                            ("após", "extubação acidental"), ("24 h após", "autoextubação"),
                                            ("após ser", "extubado"), ("por", "extubação acidental"))
                      for data in ("", " 27/12", " em 27/12")),
                    "IOT 27/12 após extubação acidental", "IOT pós-extubação acidental 27/12",
                    "reintubado pós-extubação 27/12", "IOT 27/12, após extubação acidental",
                    "reintubado por falha da VNI após extubação 27/12", "falha da VNI, re-IOT após extubação 27/12",
                    "re-IOT após extubação 27/12, PCV, VNI suspensa", "reintubado (extubado 27/12 em cateter)",
                    "reintubado em razão de extubação acidental 27/12", "re-IOT no dia seguinte à extubação acidental 27/12",
                    # com o verbo ou só pela modalidade, fora da oração da VNI
                    "extubado 27/12 em cateter, precisou reintubar", "extubado 27/12 em VNI, paciente reintubou",
                    "extubado 27/12 em VNI, optou-se por reintubar", "extubado 27/12 em cateter, optou-se por re-intubar",
                    "extubado 27/12 em VNI, por piora optou-se por intubar", "extubado 27/12 em cateter, intubei 28/12",
                    "extubado 27/12 em VNI, agora em PCV", "extubado 27/12 em VNI, agora em VCV FiO2 60%",
                    "extubado 27/12 em VNI e agora em PCV", "extubado 27/12 em VNI, evoluiu para PCV",
                    "extubado 27/12 em VNI, passou para PSV", "extubado 27/12 em VNI, hoje TQT em PSV",
                    "extubado 27/12 em cateter, foi necessário reintubar", "extubado 27/12 em VNI, houve necessidade de intubar",
                    "extubado 27/12 em VNI, decidido por reintubar", "extubado 27/12 em VNI, se fez necessário intubar",
                    "extubado 27/12 em VNI, não melhorou e optou-se por reintubar",
                    # a modalidade que substituiu a VNI: advérbio sem pontuação, data depois, verbo com destino
                    "extubado 27/12 em VNI agora em PCV", "extubado 27/12 em VNI, em PCV desde 28/12",
                    "extubado 27/12 em VNI, PCV desde ontem", "extubado 27/12 em VNI, PCV PEEP 8 desde 28/12",
                    "extubado 27/12 em VNI, evoluiu com piora para PCV", "extubado 27/12 em VNI, passou p/ PSV",
                    "extubado 27/12 em VNI, trocada por PCV", "extubado 27/12 em VNI, evoluiu com necessidade de PCV",
                    "extubado 27/12 em VNI, passou para TQT em PSV"):
            with self.subTest(sup):
                r = M.compute_leito(dict(self.LEITO, sup_o2=sup, **self.CORPO))
                self.assertEqual(secao(r, "vitais")[-1], f"Sup O2: {sup}")
                self.assertIsNotNone(r["vc"])

    def test_extubacao_planejada_continua_vm(self):
        for sup in ("IOT, previsto extubado amanhã para cateter", "IOT, previsto ser extubado amanhã para cateter",
                    "IOT, a ser extubado hoje para VNI", "IOT, deve ser extubado amanhã para cateter",
                    "IOT, vai ser extubado para VNI", "IOT, extubação programada para cateter nasal",
                    "VM em PSV, aguarda extubação para VNI", "IOT; se extubado, VNI", "TOT, extubado amanhã, cateter",
                    "TOT, falha de extubação para cateter", "IOT, extubação em VNI",
                    "IOT PCV. TRE hoje; extubação em VNI", "IOT, plano: extubação + VNI",
                    "IOT, PCV. Extubação protocolada para VNI", "IOT, extubação postergada para VNI",
                    "IOT, extubação 30/12 em VNI se TRE ok", "VM em PCV; extubação para cateter conforme TRE",
                    "TOT, PCV, em preparo de extubação para máscara", "IOT, TRE hoje, extubação 30/12 em VNI",
                    "IOT, plano: extubação 30/12 em VNI", "IOT, extubação hoje para cateter", "IOT, VNI após extubação",
                    "IOT, PCV; após extubação, VNI", "IOT, extubação será realizada em VNI",
                    "IOT, risco de extubação acidental, máscara reservada", "IOT, extubação não realizada, VNI reservada",
                    # a data sozinha não prova a extubação
                    "IOT, desmame p/ extubação 28/12", "IOT, pensar em extubação 28/12", "IOT, extubação 28/12?",
                    "VM PSV 10, extubação 28/12", "IOT, extubação indicada 28/12", "IOT, proposta de extubação 28/12",
                    "IOT, extubação (28/12)", "IOT, extubação 28/12, VNI reservada", "IOT, extubação 28/12; VNI se falha",
                    "IOT, desmame p/ extubação 28/12 em VNI", "IOT, extubação indicada 28/12 para VNI",
                    "IOT, extubação 28/12? VNI", "IOT, extubação 28/12 a confirmar, VNI",
                    "IOT, extubação 28/12 a ser realizada para VNI", "IOT, extubação 28/12 em cateter 2 L/min se TRE ok",
                    "IOT, proposta de extubação 28/12 em VNI",
                    # a extubação que falhou
                    "IOT, extubação 27/12 sem sucesso", "IOT, extubação mal sucedida 27/12",
                    "IOT, extubação 27/12 com falha", "IOT, extubação realizada 27/12 sem sucesso",
                    "IOT, extubação 27/12, sem sucesso, VNI", "IOT, extubação 27/12 em VNI sem sucesso",
                    "IOT, extubado 27/12 sem sucesso",
                    # a dúvida e a tentativa: "?" é a marca do ilegível
                    "IOT, extubado?", "IOT, extubado 28/12?", "IOT, extubado (28/12)?", "IOT, extubado 28/12 (?)",
                    "IOT, saiu da VM?", "IOT, autoextubação?", "IOT, quase autoextubação", "IOT, quase extubado",
                    "IOT, autoextubação tentativa", "IOT, autoextubação (tentativa)", "IOT, autoextubação, tentativa"):
            with self.subTest(sup):
                r = M.compute_leito(dict(self.LEITO, sup_o2=sup, **self.CORPO))
                self.assertEqual(secao(r, "vitais")[-1], f"Sup O2: {sup}")
                self.assertIsNotNone(r["vc"])

    def test_ultima_situacao_sem_tubo_nao_e_vm(self):
        for sup in ("após ser extubado da IOT, AA", "pôde ser extubado hoje da IOT, cateter 2 L/min",
                    "conseguiu ser extubado, IOT por 5 dias, máscara", "extubado, IOT por 5 dias, O2 nasal 2 L/min",
                    "extubado 30/12, IOT 5 dias, CN 2 L/min", "IOT 28/12, extubado 30/12", "extubado 30/12 (IOT 28/12)",
                    "IOT, PCV, extubado 30/12, cateter 2 L/min", "TOT 28/12, extubado da IOT 30/12, óculos nasal 2 L/min",
                    "extubado 27/12, reintubado 28/12, extubado 31/12, tenda", "desmame de VM; hoje cateter 3 L/min",
                    "extubado 27/12 em cateter, não necessitou de IOT", "extubado hoje em VNI, risco de reintubação",
                    "extubado hoje em VNI, sem necessidade de nova IOT", "VNI; se piora, IOT", "não IOT, CNAF 60 L/min",
                    "extubação 30/12, cateter 2 L/min, IOT prévia", "IOT, extubação 30/12, cateter 2 L/min",
                    "não está mais em VM, cateter 2 L/min", "TQT em BiPAP", "TOT até ontem, máscara 5 L/min",
                    # extubação que aconteceu
                    "VNI após extubação", "após extubação, cateter 2 L/min", "cateter 2 L/min pós-extubação, IOT por 5 dias",
                    "IOT, extubação realizada, cateter 2 L/min", "IOT, extubação acidental hoje, máscara 5 L/min",
                    "IOT, autoextubação hoje, máscara 5 L/min", "IOT, extubação ontem, cateter 2 L/min",
                    "IOT, TRE ok. Extubação 30/12, cateter 2 L/min", "IOT ontem, extubado 30/12, cateter 2 L/min",
                    "IOT, extubação acidental 27/12", "IOT, autoextubação 27/12", "IOT, extubação (27/12), cateter 2 L/min",
                    "IOT, extubação 27/12, falha da VNI, CNAF 50 L/min", "cateter 2 L/min, extubação 27/12, IOT por 5 dias",
                    "IOT, VNI após extubação 27/12", "IOT 22/12, VNI em PSV após extubação 27/12",
                    "IOT, extubação 27/12, cateter 2 L/min, VNI se necessário", "reintubado, extubação acidental hoje, cateter",
                    "IOT por 5 dias, cateter 2 L/min após extubação 27/12",
                    "IOT, após extubação 27/12, VNI", "IOT 22/12, após extubação 27/12, cateter 2 L/min",
                    "IOT por 5 dias, após ser extubado, AA", "reintubado 28/12, depois de extubado 31/12, cateter 2 L/min",
                    "não necessitou de IOT após extubação 27/12, cateter 2 L/min",
                    "IOT, extubação 27/12, máscara com reservatório 10 L/min",
                    # intubação que não foi feita
                    "CNAF, limiar baixo para intubação", "CNAF, baixo limiar para IOT", "CNAF, baixo limiar de intubação",
                    "CNAF, critérios de intubação ausentes",
                    "CNAF, material pronto para intubação", "VNI, possível intubação",
                    "extubado 27/12 em cateter, não precisou reintubar", "extubado 27/12 em VNI, sem necessidade de reintubar",
                    "extubado 27/12 em VNI, evitar reintubar", "CNAF, material pronto para intubar", "VNI; se piora, intubar",
                    # o infinitivo sem a ação feita: negação, plano, condição
                    "AA, sem precisar reintubar", "cateter 2 L/min, sem precisar intubar", "cateter 2 L/min, pensar em intubar",
                    "cateter 2 L/min, pode precisar intubar", "máscara 10 L/min, plano de intubar", "CNAF, antes de intubar",
                    "VNI, vigiar necessidade de intubar", "CNAF, não foi necessário intubar", "CNAF, optou-se por não intubar",
                    "CNAF, se necessário intubar", "CNAF, não houve necessidade de intubar", "CNAF, quase intubou",
                    "VNI, optou-se por manter VNI antes de intubar", "CNAF, optou-se por adiar e intubar se piora",
                    # a modalidade que é da VNI
                    "VNI, hoje com PSV 8", "VNI intermitente, agora PSV 8 PEEP 6", "extubado 27/12 em VNI, hoje PSV 6",
                    "extubado 27/12 em VNI, PSV 8, PEEP 6", "extubado 27/12 em VNI PEEP 6, PCV 14",
                    "VNI, evoluiu bem, PSV 8", "VNI, passou a noite bem, PSV 8", "VNI, piorou, PSV 12",
                    "VNI, passou a noite em PSV 8", "VNI, evoluiu bem, PCV 14", "VNI em PCV desde ontem",
                    "VNI desde ontem, PCV 14", "VNI hoje, PCV 14", "VNI, TQT ocluída, PSV 8",
                    # o plano condicional com verbo antes de "à" ou "em"
                    "cateter 2 L/min, se piora passar à VM", "CNAF, se piora proceder à IOT",
                    "extubado 27/12 em cateter, se piora proceder à IOT", "CNAF, caso piora passar à VM",
                    "CNAF. Se piora evoluir em VM", "CNAF, se apresenta piora, IOT", "CNAF, se adapta mal, IOT",
                    "CNAF, se mostra cansaço ir à IOT", "CNAF, se mantiver esforço, IOT", "CNAF, IOT se mantiver esforço",
                    "CNAF, se beneficia de VM", "CNAF, se piora clínica franca proceder à IOT",
                    "IOT, autoextubação 27/12 em tentativa de mobilização, cateter 2 L/min",
                    "extubado 27/12 em VNI, IOT 28/12 se falha da VNI", "CNAF, IOT se piora",
                    "extubado 27/12 em cateter, ventilação adequada 28/12, máscara 5 L/min"):
            with self.subTest(sup):
                self.assertFalse(M.suporte.eh_vm(sup))
                self.assertIsNone(M.compute_leito(dict(self.LEITO, sup_o2=sup, **self.CORPO))["vc"])

    def test_vm_com_outro_suporte_no_texto_continua_vm(self):
        for sup in ("VM noturna por TQT, macronebulização de dia", "em desmame de VM, PSV 8", "desmame de VM",
                    "não colaborativo em IOT", "sem sedação em IOT", "mantém-se intubado, PEEP 8", "intubado, PEEP 8",
                    "TOT, desconectado do ventilador",
                    # o "se" reflexivo
                    "se adapta bem à VM", "paciente se apresenta em VM", "paciente se mantém em VM", "se acopla bem à VM",
                    "paciente se agita em VM", "se adaptando bem à VM", "segue se adaptando à VM", "se mostra adaptado à VM",
                    "se beneficiando da VM", "se beneficia da VM", "se sente bem em VM",
                    "se comporta bem em VM", "se mantém intubado, PEEP 8", "se encontra em VM", "se mantém em uso de VM",
                    "VNI se necessário durante o dia, VM à noite"):
            with self.subTest(sup):
                self.assertTrue(M.suporte.eh_vm(sup))

    def test_suporte_sem_spo2_nao_some(self):  # o parêntese do SpO2 era o único lugar dele
        for sup in ("AA", "máscara de Venturi 50%"):
            for vitais, linhas in (({"PAS": [120, 110]}, ["PAS: 120 - 110 mmHg", f"Sup O2: {sup}"]),
                                   ({"Dx": [174]}, ["Dx: 174 mg/dl", f"Sup O2: {sup}"]), ({}, [f"Sup O2: {sup}"])):
                with self.subTest(sup=sup, vitais=vitais):
                    self.assertEqual(secao(M.compute_leito(dict(self.LEITO, vitais=vitais, sup_o2=sup)), "vitais"), linhas)

    def test_eventos_sem_fonte_sai_so_o_titulo(self):
        r = M.compute_leito(dict(self.LEITO, exame_fisico=["- Geral: corado."]), {"janela": "24 h"})
        titulos = [t for _, t, _ in r["secoes"]]
        self.assertEqual(titulos[1:], ["Laboratório:", "Exame físico:", "Evolução / Eventos 24 h:",
                                       "Impressão / Problemas ativos:", "Plano terapêutico e Condutas:"])
        self.assertEqual(secao(r, "evolucao"), [])
        self.assertIn("\n\nEvolução / Eventos 24 h:\n\nImpressão", M.render_leito(self.LEITO)[0])


if __name__ == "__main__":
    unittest.main()
