# -*- coding: utf-8 -*-
"""Leitor da evolução anterior. Rodar: python3 -m unittest discover -s tests"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import evolucao_anterior as EA  # noqa: E402
import gerar_docx  # noqa: E402
import motor  # noqa: E402
import validar  # noqa: E402

from docx import Document  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
FIXTURES = RAIZ / "tests" / "fixtures"
ANTERIOR = FIXTURES / "evolucao-anterior-ficticia.txt"
ADMISSAO = FIXTURES / "admissao-ficticia.txt"
# os blocos do leito 99 da fixture, na forma do contrato (plano de 25/12/2026, seções 2 e 3)
BLOCOS_99 = {
    "nome": "PACIENTE FICTÍCIO DE EXEMPLO",
    "documento": "evolução",
    "data": "01/01/26",
    "problemas": ["Choque séptico de foco pulmonar", "=> Pneumonia comunitária grave", "LRA KDIGO I", "HAS"],
    "historia": ["HMA: Tosse produtiva e febre há 5 dias; admitido em 30/12/25 com hipotensão e hipoxemia."],
    "antecedentes": ["AP: HAS."],
    "muc": ["MUC: Losartana 50 mg 12/12 h."],
    "alergia": "Dipirona",
    "peso_kg": 70,
    "altura_cm": 172, "admissao_uti": "30/12/2025",
    "dispositivos": [{"nome": "IOT"},
                     {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"},
                     {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "01/01/26"},
                     {"nome": "SVD", "inicio": "30/12/25"},
                     {"nome": "SNE", "inicio": "30/12/25"}],
    "uso": {"dva": ["Noradrenalina"], "sedacao": [],
            "antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"},
                             {"nome": "Azitromicina", "inicio": "30/12/25"}],
            "npt": False, "tne": True},
    "uso_nao_lido": [],
    "exames_complementares": ["- RX de tórax (30/12/25): consolidação em base direita."],
    "exame_fisico": ["- Pele e mucosas: corado, hidratado, anictérico, acianótico.",
                     "- Sistema Nervoso Central: ECG 15, sem déficits focais.",
                     "- Sistema CardioVascular: RCR 2T, BNF, TEC 3 s.",
                     "- Sistema Respiratório: MV diminuído em base direita, crepitações em base direita.",
                     "- Sistema Digestório: abdome flácido, indolor, RHA +.",
                     "- MMSS | MMII: sem edema, panturrilhas livres."],
    "impressao_anterior": ["1. Choque séptico de foco pulmonar: em piora, PAM 90 - 60 mmHg, noradrenalina 0,05 "
                           "mcg/kg/min, lactato 3,1.",
                           "2. LRA KDIGO I: em piora, CR 1,3 => 1,7, diurese 1.450 ml, BH + 400 ml."],
    "plano_anterior": ["1. Infeccioso:",
                       "- ATB: Tazocin 4,5 g EV 6/6 h + Azitromicina 500 mg EV 1x/dia (D2, I: 30/12);",
                       "- Colher hemoculturas 2 amostras;",
                       "=> Se nova febre ou piora clínica: escalonar conforme culturas.",
                       "2. Hemodinâmico:", "- Noradrenalina para meta PAM >= 65 mmHg;", "- Lactato de controle em 6 h.",
                       "3. Renal:", "- Meta diurese >= 0,5 ml/kg/h;", "- UR e CR amanhã.",
                       "4. Profilaxias: TEV: Enoxaparina 40 mg/dia; LAMG: Pantoprazol 40 mg; cabeceira 30º."],
    "laboratorio_anterior": ["HB: 11,2 => 10,8 g/dl | HT: 33 => 32 % | PLAQ: 210.000 => 180.000 /mm3",
                             "LEUCO: 16.200 => 18.400 /mm3 (seg 82% / bast 6%)",
                             "UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl",
                             "NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12",
                             "Gaso arterial (01/01 05:40): pH 7,31 / pCO2 34 / pO2 78 / HCO3 17 / BE -8 / SatO2 94 / "
                             "Lactato 3,1"],
}

FIXOS = ("internacao", "problemas", "historia", "antecedentes", "muc", "alergia", "peso_kg", "altura_cm",
         "dispositivos", "uso", "exames_complementares")
# o leito do contrato (plano, seção 2), com todas as formas de dispositivo, os prévios e o hemocomponente
LEITO_DO_CONTRATO = {
    "leito": "99", "nome": "PACIENTE FICTÍCIO DE EXEMPLO", "idade_sexo": "60M", "admissao_uti": "30/12/2025",
    "internacao": "re-internação em UTI",
    **{campo: BLOCOS_99[campo] for campo in ("problemas", "historia", "antecedentes", "muc", "alergia", "peso_kg",
                                             "altura_cm")},
    "dispositivos": [{"nome": "IOT"},
                     {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"},
                     {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "01/01/26"},
                     {"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"},
                     {"nome": "SNE", "inicio": "30/12/25", "troca": {"nome": "SNG", "data": "01/01/26"}},
                     "Outros - AVP em MSE (20G)"],
    "uso": {**BLOCOS_99["uso"],
            "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"}],
            "hemocomponentes": [{"item": "02CH", "data": "31/12/25"}]},
    "exames_complementares": ["Exames Externos:", "- RX de tórax (30/12/25): consolidação em base direita.",
                              "=> Demais achados: derrame pleural pequeno."],
}


def ida_e_volta(leito):
    """{"texto" | "word": (o leito relido, avisos)}: o motor escreve a evolução e o leitor lê de volta."""
    plantao = {"meta": EXEMPLO["meta"], "leitos": [leito]}
    preparado, _ = motor.preparar(plantao)
    with tempfile.TemporaryDirectory() as tmp:
        evo = Path(tmp) / "evo.docx"
        gerar_docx.gerar_evolucoes(plantao, evo)
        linhas = {"texto": motor.build(preparado)[0].splitlines(), "word": EA.linhas_do_arquivo(evo)}
    lidos = {meio: EA.ler(x) for meio, x in linhas.items()}
    return {meio: (leitos[leito["leito"]], [a for a in avisos if "não reconhecido — " not in a])
            for meio, (leitos, avisos) in lidos.items()}


def ler(*linhas, titulo="EVOLUÇÃO DIURNA UTI 2 01/01/26"):
    """O leito 05 de uma evolução só com estas linhas, e os avisos (menos os de exame e plano ausentes)."""
    leitos, avisos = EA.ler(["05 - FULANO FICTÍCIO", titulo, *linhas])
    return leitos["05"], [a for a in avisos if "não reconhecido — " not in a]


class IdaEVolta(unittest.TestCase):
    maxDiff = None

    def test_a_evolucao_do_plano_volta_nos_blocos_do_contrato(self):
        leitos, avisos = EA.ler(EA.linhas_do_arquivo(ANTERIOR))
        self.assertEqual(leitos["99"], BLOCOS_99)
        self.assertEqual([a for a in avisos if a.startswith("L99")], [])

    def test_o_word_da_o_mesmo_que_o_texto(self):
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "evo.docx"
            doc = Document()
            for linha in ANTERIOR.read_text(encoding="utf-8").splitlines():
                doc.add_paragraph(linha)
            doc.save(arq)
            do_word = EA.ler(EA.linhas_do_arquivo(arq))
        self.assertEqual(do_word, EA.ler(EA.linhas_do_arquivo(ANTERIOR)))

    def test_le_o_word_que_o_proprio_gerador_faz(self):
        with tempfile.TemporaryDirectory() as tmp:
            evo = Path(tmp) / "evo.docx"
            gerar_docx.gerar_evolucoes(EXEMPLO, evo)
            leitos, avisos = EA.ler(EA.linhas_do_arquivo(evo))
        l = EXEMPLO["leitos"][0]
        # o Word sai com o texto limpo pelo motor (05/12/2026); o leitor devolve esse texto, sem o recuo do subitem
        secoes = {titulo: [x.strip() for x in linhas]
                  for _, titulo, linhas in motor.compute_leito(l, EXEMPLO["meta"])["secoes"]}
        self.assertEqual(avisos, [])
        self.assertEqual(leitos["99"]["exame_fisico"], secoes["Exame físico:"])
        self.assertEqual(leitos["99"]["plano_anterior"], secoes["Plano terapêutico e Condutas:"])
        self.assertEqual(leitos["99"]["impressao_anterior"], secoes["Impressão / Problemas ativos:"])
        self.assertEqual(leitos["99"]["laboratorio_anterior"],  # sem a linha CLCR do motor
                         [x for x in secoes["Laboratório:"] if not x.startswith("CLCR")])
        for campo in ("nome", "peso_kg", "altura_cm"):  # o peso e a altura passam de um dia para o outro
            self.assertEqual(leitos["99"].get(campo), l.get(campo), campo)

    def test_o_leito_do_contrato_vai_ao_motor_e_volta_com_os_mesmos_blocos(self):
        for leito in (LEITO_DO_CONTRATO, dict(EXEMPLO["leitos"][0], **{c: BLOCOS_99[c] for c in FIXOS
                                                                       if c in BLOCOS_99})):
            for meio, (lido, avisos) in ida_e_volta(leito).items():
                with self.subTest(meio, internacao=leito.get("internacao")):
                    self.assertEqual({c: lido.get(c) for c in FIXOS}, {c: leito.get(c) for c in FIXOS})
                    self.assertEqual((lido["uso_nao_lido"], avisos), ([], []))

    def test_historia_sem_rotulo_volta_como_historia(self):  # o Word do motor não tem linha em branco entre os blocos
        historia = ["Chegou do PS com febre.", "Evoluiu com hipotensão."]
        for meio, (lido, avisos) in ida_e_volta(dict(LEITO_DO_CONTRATO, historia=historia)).items():
            with self.subTest(meio):
                self.assertEqual((lido["problemas"], lido["historia"]), (LEITO_DO_CONTRATO["problemas"], historia))
                self.assertTrue(any("Chegou do PS" in a for a in avisos), avisos)

    def test_a_fixture_e_o_texto_que_o_motor_escreve(self):
        eventos = ["Febre de 38,2 ºC às 09 h; hipotensão às 15-17 h com início de noradrenalina às 13 h.",
                   "Oligúria transitória à tarde; diurese recuperada à noite."]
        leito = dict(EXEMPLO["leitos"][0], **{c: BLOCOS_99[c] for c in FIXOS + ("exame_fisico",) if c in BLOCOS_99},
                     laboratorio=BLOCOS_99["laboratorio_anterior"], evolucao=eventos,
                     impressao=BLOCOS_99["impressao_anterior"], conduta=BLOCOS_99["plano_anterior"])
        preparado, _ = motor.preparar({"meta": EXEMPLO["meta"], "leitos": [leito]})
        da_fixture = ANTERIOR.read_text(encoding="utf-8").split("\n7 - SEGUNDO")[0]
        self.assertEqual(motor.build(preparado)[0].strip(), da_fixture.strip())

    def test_quebra_de_linha_dentro_do_paragrafo_do_word_separa_as_linhas(self):
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "evo.docx"
            doc = Document()
            doc.add_paragraph("05 - FULANO\nExame físico:\n- MMSS | MMII: sem edema.")
            doc.save(arq)
            leitos, _ = EA.ler(EA.linhas_do_arquivo(arq))
        self.assertEqual(leitos["05"]["exame_fisico"], ["- MMSS | MMII: sem edema."])

    def test_o_segundo_leito_da_fixture_com_as_variacoes(self):
        leitos, avisos = EA.ler(EA.linhas_do_arquivo(ANTERIOR))
        self.assertEqual(sorted(leitos), ["07", "99"])
        l = leitos["07"]
        self.assertEqual((l["nome"], l["data"], l["internacao"]),
                         ("SEGUNDO PACIENTE FICTÍCIO", "01/01/26", "re-internação em UTI"))
        self.assertEqual(l["historia"], ["Readmissão: retorna à UTI em 21/12/25 por dessaturação na enfermaria.",
                                         "História da Moléstia Atual (HMA): queda do nível de consciência em casa."])
        self.assertEqual((l["alergia"], l["peso_kg"], l["altura_cm"]), ("Nega", 70, 170))
        self.assertEqual(l["dispositivos"], [
            {"nome": "IOT", "inicio": "21/12", "fim": "28/12/25", "troca": {"nome": "TQT", "data": "28/12/25"}},
            {"nome": "CVC", "sitio": "VJIE", "inicio": "21/12", "fim": "30/12/25"},
            {"nome": "Cateter arterial"},
            "SVD - Sim. (21/12/25 - Atual)",
            {"nome": "SNE", "inicio": "22/12/25", "troca": {"nome": "SNG", "data": "30/12/25"}},
            {"nome": "PowerPICC", "sitio": "MSD", "inicio": "30/12/25"},
            "Outros - AVP em MSE (20G)"])
        self.assertEqual(l["uso"], {
            "dva": [], "sedacao": ["Precedex", "Fentanil"],
            "antibioticos": [{"nome": "Meropenem", "inicio": "27/12/25"}, {"nome": "Vancomicina", "inicio": "29/12/25"}],
            "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "21/12/25", "fim": "27/12/25"},
                                     {"nome": "Clindamicina", "inicio": "21/12/25", "fim": "27/12/25"},
                                     {"nome": "Gentamicina", "inicio": "21/12/25", "fim": "21/12/25"}],
            "npt": False,
            "hemocomponentes": [{"item": "02CH", "data": "29/12/25"}, {"item": "01CH", "data": "31/12/25"}]})
        self.assertEqual(l["uso_nao_lido"], ["TNE: 40 ml/h"])
        self.assertEqual(l["exames_complementares"], [
            "Exames Externos:", "- TC de crânio (20/12/25): sem sangramento.", "=> Demais achados: atrofia difusa.",
            "- Hemocultura (27/12/25): negativa."])
        self.assertEqual(len(l["exame_fisico"]), 2)
        self.assertEqual([a.split(":")[0] for a in avisos], ["L07", "L07"])  # o SVD em forma antiga e a TNE com vazão


def escrever(lido):
    """As linhas de antecedentes, dispositivos e uso que o motor escreve com o que o leitor leu."""
    return motor.fixos.antecedentes(lido) + motor.fixos.dispositivos(lido) + motor.fixos.uso(lido, "01/01/2026")


class FormasDele(unittest.TestCase):
    """Formas de linha da evolução de 20/12/2026: cada uma é lida sem aviso e sai igual do motor."""

    def confere(self, titulo, linhas, **campos):
        l, avisos = ler(titulo, *linhas) if titulo else ler(*linhas)
        self.assertEqual(avisos, [])
        self.assertEqual({c: l.get(c) for c in campos}, campos)
        self.assertEqual([motor.fixos.sem_tipografia(x) for x in escrever(l)],
                         [motor.fixos.sem_tipografia(x) for x in linhas])
        return l

    def test_dispositivo_ausente_com_espaco_antes_do_ponto(self):
        self.confere("Dispositivos:", ["SVD - Não ."], dispositivos=[{"nome": "SVD"}])

    def test_dispositivo_retirado_em_outra_forma_sai_igual_e_sem_aviso(self):
        for linha in ("PICC - Não (MSD - 02/02/25-03/03/25)", "SVD - Não (04/04/25 - ?)", "SVD - Não (04/04 - 05/05/25)",
                      "IOT - Não (02/02 a 03/03/25) => nova IOT (03/03 a 04/04/25)",
                      "CVC - Não (VJID - 06/06/25 a 07/07/25)."):
            with self.subTest(linha):
                self.confere("Dispositivos:", [linha], dispositivos=[linha])

    def test_dispositivo_retirado_nas_formas_do_contrato_continua_objeto(self):
        self.confere("Dispositivos:", ["Cateter arterial - Não (08/08/25 a ?)", "SNG - Não (05/05 a 06/06/25) => Nova SNE "
                                       "(07/06/25)."],
                     dispositivos=[{"nome": "Cateter arterial", "inicio": "08/08/25", "fim": "?"},
                                   {"nome": "SNG", "inicio": "05/05", "fim": "06/06/25",
                                    "troca": {"nome": "Nova SNE", "data": "07/06/25"}}])

    def test_retirado_com_troca_em_outra_forma_sai_igual_e_o_novo_vai_para_a_ficha(self):
        for linha, novo in (("SNE - Não (05/05/25-06/06/25) => Nova SNE (07/06/25)", "Nova SNE 07/06"),
                            ("SNE - Não (05/05 - 06/06/25) => SNG (07/06/25).", "SNG 07/06"),
                            ("IOT - Não (05/05/25 a 06/06/25) => TQT (06/06/25)", "TQT 06/06"),
                            ("CVC - Não (VJID - 05/05/25-06/06/25) => PICC (MSD - 07/06/25)", "PICC MSD 07/06"),
                            ("SNE - Não (05/05/25-06/06/25) => SNG (07/06/25-08/06/25)", "")):
            with self.subTest(linha):
                l = self.confere("Dispositivos:", [linha], dispositivos=[linha])
                self.assertEqual(motor.fixos.disp_da_ficha(l), novo)

    def test_retirado_que_volta_ainda_presente_avisa(self):  # "- Atual" depois do "=>": não é linha de retirado
        linha = "IOT - Não (02/02 a 03/03/25) => nova IOT (03/03/25 - Atual)"
        l, avisos = ler("Dispositivos:", linha)
        self.assertEqual(l["dispositivos"], [linha])
        self.assertTrue(any(linha in a for a in avisos), avisos)

    def test_antibioticos_so_com_cursos_previos(self):
        self.confere("Uso:", ["Antibióticos: Meropenem (02/02/25 a 03/03/25) // Amicacina (04/04 a 05/05/25) // "
                              "Teicoplanina (28/12 a 01/01/26)."],
                     uso={"antibioticos": [], "antibioticos_previos": [
                         {"nome": "Meropenem", "inicio": "02/02/25", "fim": "03/03/25"},
                         {"nome": "Amicacina", "inicio": "04/04/25", "fim": "05/05/25"},
                         {"nome": "Teicoplanina", "inicio": "28/12/25", "fim": "01/01/26"}]})

    def test_curso_unico_ou_em_uso_nao_vira_antibiotico_previo(self):  # só a lista com "//" é de cursos encerrados
        for linha in ("Antibióticos: Em uso de Meropenem (02/02/25 a 03/03/25)", "Antibióticos: Meropenem (02/02/25 a "
                      "03/03/25)", "Antibióticos: Meropenem (02/02 a 03/03/25) // Em uso de Amicacina (04/04 a 05/05/25)"):
            with self.subTest(linha):
                l, avisos = ler("Uso:", linha)
                self.assertEqual((l["uso"], l["uso_nao_lido"]), ({}, [linha]))
                self.assertTrue(any(linha in a for a in avisos), avisos)

    def test_retirado_com_travessao_sai_igual_e_fica_fora_da_ficha(self):
        for linha in ("SVD – Não (VJID - 02/02/25 a 03/03/25)", "IOT – Não (02/02/25 a ?)"):
            with self.subTest(linha):
                l = self.confere("Dispositivos:", [linha])
                self.assertEqual(motor.fixos.disp_da_ficha(l), "")

    def test_itens_do_uso_na_mesma_linha(self):
        self.confere("Uso:", ["Drogas Vasoativas: Não || Sedação: Não || NPT: Não || TNE: Sim", "Antibióticos: Não.",
                              "=> Prévios: Ceftriaxona + Claritromicina (30/12/25 Apenas).",
                              "Hemocomponentes: 02CH (31/12/25)"])
        self.confere("Uso:", ["Drogas vasoativas: Não", "Sedação: Não", "Antibióticos: Não .", "NPT: Não || TNE: Não"])

    def test_peso_e_alergia_com_o_rotulo_dele(self):
        for linhas, campos in ((["Composição corporal: Altura 180 cm | Peso 80 kg", "MUC: AAS."],
                                {"peso_kg": 80, "altura_cm": 180}),
                               (["Peso: 60 kg | Altura: 1,60 m.", "ALERGIAS: Nega."],
                                {"peso_kg": 60, "altura_cm": 160, "alergia": "Nega."}),
                               (["AP: HAS.", "Peso aprox.: 65kg."], {"peso_kg": 65})):
            with self.subTest(linhas):
                self.confere(None, linhas, **campos)

    def test_linha_na_forma_do_motor_nao_vai_para_linhas_da_fonte(self):
        l = self.confere(None, ["AP: HAS.", "Peso: 70 kg | Altura: 170 cm", "Alergias: Nega"])
        self.assertNotIn("linhas_da_fonte", l)

    def test_antibiotico_em_uso_na_mesma_linha_que_outro_item_sai_igual(self):
        for linha in ("Sedação: Não || Antibióticos: Sim - Tazocin (DI: 30/12/25 - Atual) || NPT: Não || TNE: Sim",
                      "Antibióticos: Sim - Tazocin + Azitromicina (30/12/25 - Atual) || NPT: Não."):
            with self.subTest(linha):
                self.confere("Uso:", [linha])

    def test_antibiotico_em_uso_sozinho_na_linha_fica_na_forma_do_motor(self):
        l, _ = ler("Uso:", "Antibióticos: Sim - Tazocin (DI: 30/12/25 - Atual)")
        self.assertNotIn("linhas_da_fonte", l)

    def test_linha_lida_em_parte_fica_fora_de_linhas_da_fonte(self):
        for titulo, linha in (("Uso:", "Sedação: Não || TNE: 40 ml/h"), ("AP: HAS.", "Peso aprox.: 65kg (alérgico a X)"),
                              ("AP: HAS.", "Peso atual (balança): 70 kg | IMC 24")):
            with self.subTest(linha):
                self.assertNotIn("linhas_da_fonte", ler(titulo, linha)[0])

    def test_risco_entre_os_leitos_nao_entra_no_plano(self):
        l, avisos = ler("Plano terapêutico e Condutas:", "1. Renal: UR e CR amanhã.", "---")
        self.assertEqual((l["plano_anterior"], avisos), (["1. Renal: UR e CR amanhã."], []))


class BlocosFixos(unittest.TestCase):
    def test_titulo_nas_ordens_que_ele_escreve(self):
        for titulo in ("EVOLUÇÃO DIURNA UTI 2 01/01/26", "EVOLUÇÃO DIURNA - 01/01/26 - UTI 2",
                       "EVOLUÇÃO DIURNA 01/01/26 - UTI 2", "EVOLUÇÃO DIURNA - UTI 2 - 01/01/26",
                       "EVOLUÇÃO MÉDICA DIURNA UTI 2 - 01-01-26",
                       "60M  ·  D3 UTI  ·  Evolução diurna UTI 2  ·  01/01/2026"):  # o Word de antes deste formato
            with self.subTest(titulo):
                l, avisos = ler(titulo=titulo)
                self.assertEqual((l["documento"], l["data"], avisos), ("evolução", "01/01/26", []))

    def test_sem_data_no_titulo_vira_interrogacao_e_avisa(self):  # "?" é o que o contrato aceita
        l, avisos = ler(titulo="EVOLUÇÃO DIURNA UTI 2")
        self.assertEqual(l["data"], "?")
        self.assertTrue(any("data" in a for a in avisos), avisos)

    def test_sem_data_no_titulo_vale_a_que_quem_chama_da(self):
        linhas = ["05 - FULANO", "EVOLUÇÃO DIURNA UTI 2", "Paciente de 60 anos, em 3º dia de internação em UTI por quadro "
                  "de:", "1. HAS"]
        leitos, avisos = EA.ler(linhas, "01/01/26")
        self.assertEqual((leitos["05"]["data"], leitos["05"]["admissao_uti"]), ("01/01/26", "30/12/2025"))
        self.assertFalse([a for a in avisos if "sem a data" in a])
        linhas[1] += " 02/01/26"
        self.assertEqual(EA.ler(linhas, "01/01/26")[0]["05"]["data"], "02/01/26")

    def test_admissao_sem_data_no_titulo_vale_a_que_quem_chama_da(self):
        linhas = EA.linhas_do_arquivo(ADMISSAO)
        linhas[1] = "ADMISSÃO UTI 2"
        l = EA.ler(linhas, "30/12/25")[0]["98"]
        self.assertEqual((l["documento"], l["data"], l["admissao_uti"]), ("admissão", "30/12/25", "30/12/2025"))
        l = EA.ler(linhas)[0]["98"]  # sem data nenhuma, o dia de UTI fica para quem preenche
        self.assertEqual((l["data"], "admissao_uti" in l), ("?", False))
        linhas[1] = "ADMISSÃO UTI 2 - 01-01-26"
        self.assertEqual(EA.ler(linhas, "30/12/25")[0]["98"]["admissao_uti"], "01/01/2026")

    def test_abertura(self):
        for frase, internacao in (
                ("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", None),
                ("Paciente de 60 anos, em 3º dia de internação UTI devido quadro de:",
                 "internação UTI devido quadro de"),
                ("Paciente de 60 anos, em 3º dia de reinternação em UTI por quadro de:", "reinternação em UTI"),
                ("Paciente de 60 anos, em 3º dia de internação em unidade semi-intensiva por quadro de:",
                 "internação em unidade semi-intensiva")):
            with self.subTest(frase):
                l, avisos = ler(frase, "1. Sepse", "=> foco urinário", "2. HAS")
                self.assertEqual(l.get("internacao"), internacao)
                self.assertEqual(l["problemas"], ["Sepse", "=> foco urinário", "HAS"])
                self.assertEqual(avisos, [])

    def test_o_que_a_abertura_traz_a_mais_vira_aviso(self):
        for frase, trecho in (("Paciente de 60 anos, acamado, em 3º dia de internação em UTI por quadro de:", "acamado"),
                              ("Paciente de 60 anos, em 3º dia de internação em UTI (30/12/25) por quadro de:",
                               "30/12/25")):
            with self.subTest(frase):
                l, avisos = ler(frase, "1. Sepse")
                self.assertEqual(l["problemas"], ["Sepse"])
                self.assertTrue(any(trecho in a for a in avisos), avisos)

    def test_problemas_com_a_numeracao_automatica_do_word(self):  # o número da lista não vem no texto do parágrafo
        l, _ = ler("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", "Sepse", "=> urinária", "HAP")
        self.assertEqual(l["problemas"], ["Sepse", "=> urinária", "HAP"])

    def test_problema_sem_numero_no_meio_da_lista_numerada_fica_nos_problemas(self):
        l, avisos = ler("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", "1. Sepse", "LRA",
                        "=> KDIGO I", "2. HAS", "- controlada", "HMA: febre.")
        self.assertEqual((l["problemas"], l["historia"], avisos),
                         (["Sepse", "LRA", "=> KDIGO I", "HAS", "- controlada"], ["HMA: febre."], []))

    def test_texto_sem_rotulo_depois_dos_problemas_fica_na_historia_e_avisa(self):
        l, avisos = ler("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", "1. Sepse", "",
                        "Chegou do PS com febre.")
        self.assertEqual((l["problemas"], l["historia"]), (["Sepse"], ["Chegou do PS com febre."]))
        self.assertTrue(any("Chegou do PS" in a for a in avisos), avisos)

    def test_rotulos_da_historia_dos_antecedentes_e_da_medicacao(self):
        for campo, linhas in (
                ("historia", ("História da Moléstia Atual (HMA): febre.", "HMA: febre.", "HPMA: febre.", "HAP: febre.",
                              "Admissão (30/12/25): febre.", "Admissão: febre.", "Readmissão: febre.")),
                ("antecedentes", ("AP: HAS.", "Antecedentes: HAS.", "Antecedentes pessoais: HAS.")),
                ("muc", ("MUC: AAS.", "Medicações de uso domiciliar: AAS.", "Medicamentos de uso domiciliar: AAS."))):
            for linha in linhas:
                with self.subTest(linha):
                    l, avisos = ler(linha, "Dispositivos:")
                    self.assertEqual({c: l[c] for c in ("historia", "antecedentes", "muc")},
                                     {"historia": [], "antecedentes": [], "muc": [], campo: [linha]})
                    self.assertEqual(avisos, [])

    def test_rotulo_sozinho_na_linha_segue_com_o_texto_de_baixo(self):
        l, _ = ler("Admissão", "Veio do PS.", "", "Segundo parágrafo.", "Antecedentes", "HAS.", "Hábitos:", "Tabagista.",
                   "MUC:", "- AAS;", "Alergias:", "Dipirona", "Uso:")
        self.assertEqual(l["historia"], ["Admissão", "Veio do PS.", "Segundo parágrafo."])
        self.assertEqual(l["antecedentes"], ["Antecedentes", "HAS.", "Hábitos:", "Tabagista."])
        self.assertEqual((l["muc"], l["alergia"]), (["MUC:", "- AAS;"], "Dipirona"))

    def test_alergias(self):
        for linha, valor in (("Alergias: Nega", "Nega"), ("ALERGIAS: Dipirona | AAS", "Dipirona | AAS")):
            with self.subTest(linha):
                self.assertEqual(ler(linha)[0]["alergia"], valor)
        self.assertNotIn("alergia", ler("MUC: AAS.")[0])

    def test_alergias_em_lista_embaixo_do_rotulo(self):
        for itens, valor in ((("- Dipirona", "- AAS;"), "Dipirona; AAS"), (("• Dipirona", "2. AAS"), "Dipirona; AAS"),
                             (("Dipirona", "AAS"), "Dipirona; AAS"), (("", "- Dipirona"), "Dipirona")):
            for fim in ("MUC: Losartana.", "Peso: 70 kg", "Dispositivos:"):
                with self.subTest((itens, fim)):
                    l, avisos = ler("Alergias:", *itens, fim)
                    self.assertEqual((l["alergia"], l["antecedentes"], avisos), (valor, [], []))

    def test_a_lista_de_alergias_acaba_na_linha_em_branco_no_peso_ou_no_titulo(self):
        for corte in ("", "Peso: 70 kg", "Hábitos:"):
            with self.subTest(corte):
                l, avisos = ler("Alergias:", "- Dipirona", "- AAS", corte, "Tabagista.")
                self.assertEqual(l["alergia"], "Dipirona; AAS")
                self.assertEqual(l["antecedentes"][-1], "Tabagista.")
                self.assertTrue(any("Tabagista" in a for a in avisos), avisos)

    def test_alergia_com_o_agente_antes_dos_dois_pontos_fica_inteira_e_chega_ao_alerta(self):
        for linhas, valor in ((["Alergia a dipirona: urticária"], "Alergia a dipirona: urticária"),
                              (["Alergias (dipirona): choque anafilático"], "Alergias (dipirona): choque anafilático"),
                              (["Alergia a dipirona:"], "Alergia a dipirona:"),
                              (["ALERGIA A DIPIRONA:"], "ALERGIA A DIPIRONA:"),
                              (["Alergia a dipirona:", "- urticária", "- edema"], "Alergia a dipirona: urticária; edema"),
                              (["Alergia a contraste iodado, AAS e dipirona: urticária"],
                               "Alergia a contraste iodado, AAS e dipirona: urticária"),
                              (["Peso: 70 kg | Alergia a dipirona: urticária"], "Alergia a dipirona: urticária")):
            for antes in ("HMA: febre.", "1. Sepse"):
                with self.subTest(linhas, antes=antes):
                    l, avisos = ler("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", antes, *linhas,
                                    "Dispositivos:", "IOT - Não.")
                    self.assertEqual(l["alergia"], valor)
                    self.assertTrue(any(linhas[0].split(" | ")[-1] in a for a in avisos), avisos)
                    _, do_motor = motor.build({"leito": "05", "alergia": l["alergia"],
                                               "terapias": ["Dipirona 1 g EV 6/6 h"]})
                    self.assertTrue(any("ALERTA: alergia" in a and "dipirona prescrito" in a for a in do_motor), do_motor)

    def test_rotulo_de_alergia_so_com_qualificador_conhecido_sai(self):
        for rotulo in ("Alergias medicamentosas:", "Alergias conhecidas:", "Alergias referidas:", "Alergia (medicamentosa):",
                       "Alergias medicamentosas conhecidas:", "ALERGIAS E RESTRIÇÕES:", "Alergia a medicamentos:"):
            for linhas in ([rotulo + " Dipirona"], [rotulo, "- Dipirona"]):
                with self.subTest(linhas):
                    l, avisos = ler("HMA: febre.", *linhas, "Dispositivos:", "IOT - Não.")
                    self.assertEqual((l["alergia"], avisos), ("Dipirona", []))

    def test_a_lista_de_alergias_chega_inteira_na_checagem(self):  # com " | ", o "Nega outras" esconde a dipirona
        l, _ = ler("Alergias:", "- Nega outras", "- Dipirona")
        _, avisos = motor.build({"leito": "05", "alergia": l["alergia"], "terapias": ["Dipirona 1 g EV 6/6 h"]})
        self.assertTrue(any("ALERTA: alergia" in a and "dipirona prescrito" in a for a in avisos), avisos)

    def test_linha_solta_depois_das_alergias_fica_nos_antecedentes_e_avisa(self):
        l, avisos = ler("Alergias: Nega", "Tabagista.")
        self.assertEqual((l["alergia"], l["antecedentes"]), ("Nega", ["Tabagista."]))
        self.assertTrue(any("Tabagista" in a for a in avisos), avisos)

    def test_peso_e_altura_saem_do_bloco(self):
        for linha, kg, cm in (("Peso: 66 kg | Altura: 1,53 m.", 66, 153),
                              ("Peso aprox.: 70kg.", 70, None),
                              ("Composição corporal: Altura 170 cm | Peso 80 kg", 80, 170),
                              ("Peso aprox.: 70kg // Altura: 170cm", 70, 170),
                              ("Peso: 66,5 kg | Altura: 1,7 m", 66.5, 170)):
            with self.subTest(linha):
                l, avisos = ler("AP: HAS.", linha, "MUC: AAS.")
                self.assertEqual((l.get("peso_kg"), l.get("altura_cm")), (kg, cm))
                self.assertEqual((l["antecedentes"], l["muc"], avisos), (["AP: HAS."], ["MUC: AAS."], []))

    def test_peso_com_qualificador_vai_para_o_campo_e_o_validador_aceita_o_bloco(self):
        for linha, kg, cm in (("Peso estimado: 70 kg", 70, None), ("Peso atual: 70 kg", 70, None),
                              ("Peso (aprox.): 70kg", 70, None), ("Peso atual (balança): 70 kg", 70, None),
                              ("Peso estimado: 70 kg | Altura (referida): 1,72 m", 70, 172),
                              ("Altura estimada (joelho): 172 cm", None, 172),
                              ("Composição corporal (estimada): Altura 172 cm | Peso 70 kg", 70, 172)):
            for rotulo, campo in (("HMA: tosse.", "historia"), ("AP: HAS.", "antecedentes"), ("MUC: AAS.", "muc")):
                with self.subTest((linha, campo)):
                    l, avisos = ler(rotulo, linha)
                    self.assertEqual((l.get("peso_kg"), l.get("altura_cm"), l[campo], avisos), (kg, cm, [rotulo], []))
                    self.assertEqual(validar._textos_fixos(l, "L99"), [])

    def test_peso_atual_ao_lado_do_habitual(self):
        for linha in ("Peso habitual: 80 kg | Peso atual: 70 kg", "Peso atual: 70 kg | Peso habitual: 80 kg"):
            with self.subTest(linha):
                l, avisos = ler("HMA: tosse.", linha)
                self.assertEqual((l["peso_kg"], l["historia"]), (70, ["HMA: tosse.", "Peso habitual: 80 kg"]))
                self.assertTrue(any("Peso habitual: 80 kg" in a for a in avisos), avisos)

    def test_peso_no_fim_da_linha_dos_antecedentes(self):
        l, _ = ler("AP: HAS. | Peso: 70 kg | Altura: 1,70 m")
        self.assertEqual((l["antecedentes"], l["peso_kg"], l["altura_cm"]), (["AP: HAS."], 70, 170))

    def test_peso_ilegivel_vira_aviso(self):
        for linha, trecho in (("Peso: ? kg", "? kg"), ("Peso: 70 kg | Altura: ilegível", "Altura: ilegível"),
                              ("Peso estimado: ? kg", "Peso estimado: ? kg"),
                              ("Peso: 70 kg | Altura: 1,70 m (estimada)", "estimada")):
            with self.subTest(linha):
                l, avisos = ler("AP: HAS.", linha)
                self.assertEqual(l["antecedentes"], ["AP: HAS."])
                self.assertTrue(any(trecho in a for a in avisos), avisos)

    def test_parentese_do_peso_so_sai_sem_aviso_se_for_a_fonte_da_medida(self):
        for linha in ("Peso: 70 kg (balança, leito, 30/10/2026)", "Peso: 70 kg (estimado pela altura do joelho)",
                      "Peso: 70 kg (referido pela filha) | Altura (estimada): 170 cm", "Peso: 70 kg (IMC 24)",
                      "Peso: 70 kg | Peso predito: 46 kg (VC 6 - 8 ml/kg: 276 - 368 ml)"):
            with self.subTest(linha):
                l, avisos = ler("AP: HAS.", linha)
                self.assertEqual((l["peso_kg"], l["antecedentes"], avisos), (70, ["AP: HAS."], []))
        for linha in ("Peso: 70 kg (alérgico a dipirona)", "Peso: 70 kg (alérgico a dipirona) | Altura: 170 cm",
                      "Peso: 70 kg (balança; alérgico a dipirona)", "Peso: 70 kg | IMC 24 (alérgico a dipirona)"):
            with self.subTest(linha):
                l, avisos = ler("AP: HAS.", linha)
                self.assertEqual((l["peso_kg"], l["antecedentes"]), (70, ["AP: HAS."]))
                self.assertTrue(any("linha do peso com texto que não foi lido" in a and "alérgico a dipirona" in a
                                    for a in avisos), avisos)

    def test_rotulo_na_linha_do_peso_abre_o_bloco_dele(self):
        for linha, campos in (
                ("Peso: 70 kg | Altura: 1,70 m | Alergias: Dipirona", {"alergia": "Dipirona"}),
                ("Peso: 70 kg | Alergias: Dipirona | AAS | Altura: 1,70 m", {"alergia": "Dipirona | AAS"}),
                ("Peso: 70 kg // Altura: 170 cm // MUC: AAS. // Alergias: Dipirona",
                 {"muc": ["MUC: AAS."], "alergia": "Dipirona"}),
                ("Peso: 70 kg. Altura: 1,70 m. Alergias: Dipirona", {"alergia": "Dipirona"}),
                ("Peso: 70 kg | Altura: 1,70 m Alergias: Dipirona", {"alergia": "Dipirona"}),
                ("Altura: 170 cm | Peso: 70 kg | IMC 24 // Alergias: Dipirona", {"alergia": "Dipirona"}),
                ("Peso: 70 kg | Altura: 170 cm | HMA: febre.", {"historia": ["HMA: febre."]}),
                ("Peso: 70 kg | Altura: 170 cm | AP: DM2.", {"antecedentes": ["AP: HAS.", "AP: DM2."]})):
            with self.subTest(linha):
                l, avisos = ler("AP: HAS.", linha, "Dispositivos:")
                esperado = {"historia": [], "antecedentes": ["AP: HAS."], "muc": [], "alergia": None,
                            "peso_kg": 70, "altura_cm": 170, **campos}
                self.assertEqual({c: l.get(c) for c in esperado}, esperado)
                self.assertTrue(any("linha do peso" in a for a in avisos), avisos)

    def test_texto_a_mais_na_linha_do_peso_fica_no_bloco_e_avisa(self):
        for antes, campo in (("AP: HAS.", "antecedentes"), ("HMA: febre.", "historia"), ("MUC: AAS.", "muc")):
            with self.subTest(antes):
                l, avisos = ler(antes, "Peso: 70 kg, perdeu 10 kg em um mês")
                self.assertEqual((l[campo], l["peso_kg"]), ([antes, "perdeu 10 kg em um mês"], 70))
                self.assertTrue(any("perdeu 10 kg" in a for a in avisos), avisos)

    def test_texto_a_mais_na_linha_do_peso_nao_vira_problema_nem_alergia(self):
        l, _ = ler("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", "1. Sepse",
                   "Peso: 70 kg, acamado", "Alergias:", "- Dipirona", "Altura: 170 cm, cadeirante")
        self.assertEqual((l["problemas"], l["alergia"], l["antecedentes"]),
                         (["Sepse"], "Dipirona", ["acamado", "cadeirante"]))

    def test_peso_e_altura_em_outra_forma_ficam_intactos_no_bloco_e_avisam(self):
        for linha in ("Peso habitual: 80 kg há 3 meses; hoje caquético.", "Altura 2 m de queda, sem TCE.",
                      "Peso 80 kg antes da cirurgia.", "Altura da queda: 2 m."):
            for rotulo, campo in (("HMA: queda em casa.", "historia"), ("AP: HAS.", "antecedentes")):
                with self.subTest((linha, campo)):
                    l, avisos = ler(rotulo, linha)
                    self.assertEqual(l[campo], [rotulo, linha])
                    self.assertFalse({"peso_kg", "altura_cm"} & set(l))
                    self.assertTrue(any(linha in a for a in avisos), avisos)

    def test_peso_em_outra_forma_ao_lado_da_linha_do_peso(self):
        for linha, lido, sobra in (("Altura: 170 cm | Peso habitual: 80 kg", (None, 170), "Peso habitual: 80 kg"),
                                   ("Peso: 70 kg, altura da queda 2 m", (70, None), "altura da queda 2 m")):
            with self.subTest(linha):
                l, avisos = ler("HMA: queda.", linha)
                self.assertEqual((l.get("peso_kg"), l.get("altura_cm")), lido)
                self.assertEqual(l["historia"], ["HMA: queda.", sobra])
                self.assertTrue(any(sobra in a for a in avisos), avisos)

    def test_peso_em_outra_forma_nao_vira_problema_nem_alergia(self):
        l, avisos = ler("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", "1. Sepse",
                        "Peso habitual: 80 kg", "Alergias:", "- Dipirona", "Peso seco: 70 kg | MUC: AAS.")
        self.assertEqual((l["problemas"], l["alergia"], l["antecedentes"], l["muc"]),
                         (["Sepse"], "Dipirona", ["Peso habitual: 80 kg", "Peso seco: 70 kg"], ["MUC: AAS."]))
        self.assertEqual(len(avisos), 2)

    def test_peso_em_outra_forma_nao_esconde_a_alergia(self):
        l, _ = ler("AP: HAS.", "Peso habitual: 80 kg | Alergias: Dipirona")
        self.assertEqual((l["antecedentes"], l["alergia"]), (["AP: HAS.", "Peso habitual: 80 kg"], "Dipirona"))

    def test_peso_em_outra_forma_nos_sinais_vitais_avisa(self):
        _, avisos = ler("Sinais vitais + balanço 24 h:", "PAS: 132 - 88 mmHg", "Peso seco: 70 kg")
        self.assertTrue(any("Peso seco: 70 kg" in a for a in avisos), avisos)

    def test_dois_pesos_diferentes_viram_aviso(self):
        l, avisos = ler("Peso: 70 kg", "Sinais vitais + balanço 24 h:", "Peso: 72 kg")
        self.assertEqual(l["peso_kg"], 72)
        self.assertTrue(any("70" in a and "72" in a for a in avisos), avisos)

    def test_dispositivo_em_forma_antiga_fica_texto_e_avisa(self):
        for linha in ("CVC - Sim. (01/01/26 - Atual)", "CVC - VJID (01/01)", "CVC - Sim (30/12)", "CVC -",
                      "IOT - Não. CVC - Não.", "IOT - Não. | CVC - Não.", "IOT | CVC - Não.", "SNE => SNG - Não.",
                      "CVC - Sim (30/12) - Não.", "CVC – VJID – Sim (01/01/26)"):
            with self.subTest(linha):
                l, avisos = ler("Dispositivos:", linha)
                self.assertEqual(l["dispositivos"], [linha])
                self.assertTrue(any(linha in a for a in avisos), avisos)

    def test_dispositivo_com_data_ilegivel(self):
        self.assertEqual(ler("Dispositivos:", "CVC - Sim (VJID - ?)")[0]["dispositivos"],
                         [{"nome": "CVC", "sitio": "VJID", "inicio": "?"}])

    def test_antibiotico_nas_formas_com_nome_e_data_de_inicio(self):
        um = [{"nome": "Tazocin", "inicio": "30/12/25"}]
        dois = um + [{"nome": "Azitromicina", "inicio": "31/12/25"}]
        for texto, esperado in (("Não.", []), ("Sim - Tazocin (D2, I: 30/12/25 - Atual)", um),
                                ("Sim - Tazocin (DI: 30/12/25 - Atual)", um), ("Sim - Tazocin (30/12/25 - Atual)", um),
                                ("Tazocin (I: 30/12/25) e Azitromicina (I: 31/12/25).", dois),
                                ("Sim - Tazocin (D2, I: 30/12/25 - Atual) + Azitromicina (D1, I: 31/12/25 - Atual)", dois)):
            with self.subTest(texto):
                l, avisos = ler("Uso:", "Antibióticos: " + texto)
                self.assertEqual((l["uso"], l["uso_nao_lido"], avisos), ({"antibioticos": esperado}, [], []))

    def test_uso_fora_da_forma_sai_como_texto_avisa_e_nao_vira_nao(self):
        for linha in ("Antibióticos: Sim - Tazocin 4,5 g EV 6/6 h (D2, I: 30/12/25 - Atual)",
                      "Antibióticos: Tazocin", "Antibióticos: Sim - Tazocin (D2, I: 30/12 - Atual)",
                      "Drogas Vasoativas: Noradrenalina 0,1 mcg/kg/min", "Drogas Vasoativas: Sim.",
                      "Sedação: Sim. Fentanil + Midazolam (30/12/25 - Atual).", "Sedação: Não (desligada às 08 h)",
                      "Sedação:", "TNE: Sim. 50 ml/h", "Hemocomponentes: 02CH", "=> Prévios: Ceftriaxona",
                      "Corticoide: hidrocortisona"):
            with self.subTest(linha):
                l, avisos = ler("Uso:", linha)
                self.assertEqual((l["uso"], l["uso_nao_lido"]), ({}, [linha]))
                self.assertTrue(any(linha in a for a in avisos), avisos)

    def test_uso_com_barra_simples_e_rotulo_curto(self):
        l, _ = ler("Uso:", "DVA: Não. | Sedação: Não. | ATB: Não. | NPT: Não. | TNE: Sim.")
        self.assertEqual(l["uso"], {"dva": [], "sedacao": [], "antibioticos": [], "npt": False, "tne": True})

    def test_titulo_desconhecido_avisa(self):
        l, avisos = ler("Laboratório:", "HB: 10 g/dl", "Escores:", "SOFA 4")
        self.assertIn("SOFA 4", l["laboratorio_anterior"])
        self.assertTrue(any("Escores" in a for a in avisos), avisos)

    def test_sistema_sem_numero_no_plano_nao_corta_o_plano(self):  # numeração automática do Word
        l, avisos = ler("Plano terapêutico e Condutas:", "Infeccioso:", "- Suspendo Rocefin;")
        self.assertEqual((l["plano_anterior"], avisos), (["Infeccioso:", "- Suspendo Rocefin;"], []))

    def test_variacoes_dos_titulos_do_dia(self):
        l, avisos = ler("Sinais vitais + balanço 24 h:", "Infusões:", "", "Laboratório (01/01/26):", "HB: 10 g/dl", "",
                        "Condutas:", "1. Suspendo Rocefin")
        self.assertEqual((l["laboratorio_anterior"], l["plano_anterior"], avisos),
                         (["HB: 10 g/dl"], ["1. Suspendo Rocefin"], []))

    def test_laboratorio_dentro_dos_exames_complementares_e_titulo_de_grupo(self):
        for titulo in ("Laboratório (30/12/25):", "Laboratório:", "Exames laboratoriais:"):
            with self.subTest(titulo):
                bloco = ["- RX de tórax (30/12/25): normal.", titulo, "HB: 9 g/dl", "- TC (31/12/25): ok."]
                l, avisos = ler("Exames Complementares:", *bloco, "", "Sinais vitais + balanço 24 h:",
                                "FC: 90 - 80 bpm", "", "Laboratório:", "HB: 10 g/dl")
                self.assertEqual((l["exames_complementares"], l["laboratorio_anterior"]), (bloco, ["HB: 10 g/dl"]))
                self.assertTrue(any(titulo in a for a in avisos), avisos)

    def test_sinais_vitais_sem_dois_pontos_no_fim_fecham_os_exames_complementares(self):
        for vitais in (["Sinais vitais + balanço 24 h: PAS: 132 - 88 mmHg | FC: 90 - 80 bpm"],
                       ["Sinais vitais + balanço 24 h", "FC: 90 - 80 bpm"], ["SINAIS VITAIS 24 H", "FC: 90 - 80 bpm"]):
            with self.subTest(vitais):
                l, avisos = ler("Exames Complementares:", "- RX de tórax (30/12/25): normal.", *vitais,
                                "Laboratório:", "HB: 10 => 9 g/dl", "Exame físico:", "BEG")
                self.assertEqual((l["exames_complementares"], l["laboratorio_anterior"], l["exame_fisico"]),
                                 (["- RX de tórax (30/12/25): normal."], ["HB: 10 => 9 g/dl"], ["BEG"]))
                self.assertTrue(any(vitais[0] in a for a in avisos), avisos)

    def test_sinais_vitais_na_historia_e_no_plano_continuam_texto(self):
        l, _ = ler("HMA: dispneia.", "Sinais vitais estáveis na chegada.", "Condutas:", "Sinais vitais de 2/2 h")
        self.assertEqual((l["historia"], l["plano_anterior"]),
                         (["HMA: dispneia.", "Sinais vitais estáveis na chegada."], ["Sinais vitais de 2/2 h"]))

    def test_laboratorio_so_dentro_dos_exames_complementares_avisa_que_o_anterior_ficou_vazio(self):
        l, avisos = ler("Exames Complementares:", "- RX de tórax (30/12/25): normal.", "Laboratório:",
                        "HB: 10 => 9 g/dl", "Exame físico:", "BEG")
        self.assertEqual(l["exames_complementares"][1:], ["Laboratório:", "HB: 10 => 9 g/dl"])
        self.assertEqual(len([a for a in avisos if "laboratorio_anterior ficou vazio" in a]), 1, avisos)
        _, avisos = ler("Exames Complementares:", "Laboratório:", "HB: 9 g/dl", "Sinais vitais + balanço 24 h:",
                        "Laboratório:", "HB: 10 g/dl")
        self.assertFalse(any("ficou vazio" in a for a in avisos), avisos)

    def test_laboratorio_numa_linha_so_depois_dos_sinais_vitais_avisa(self):
        for vitais in ("Sinais vitais + balanço 24 h:", "Sinais vitais + balanço 24 h: FC: 90 - 80 bpm"):
            with self.subTest(vitais):
                _, avisos = ler("Exames Complementares:", "- RX (30/12/25): normal.", vitais, "Laboratório: HB: 10 g/dl")
                self.assertTrue(any("Laboratório: HB: 10 g/dl" in a for a in avisos), avisos)

    def test_titulo_desconhecido_depois_dos_sinais_vitais_avisa(self):
        _, avisos = ler("Sinais vitais + balanço 24 h:", "PAS: 132 - 88 mmHg", "", "Hipóteses:", "Sepse")
        self.assertTrue(any("Hipóteses:" in a for a in avisos), avisos)

    def test_alergia_no_meio_de_outra_linha_avisa(self):
        l, avisos = ler("AP: HAS. Alergias: Dipirona")
        self.assertEqual(l["antecedentes"], ["AP: HAS. Alergias: Dipirona"])
        self.assertTrue(any("alergia" in a and "Dipirona" in a for a in avisos), avisos)

    def test_titulo_do_dia_dentro_da_historia_avisa(self):  # daí em diante, AP, peso e alergia vão para o bloco dele
        for titulo, bloco in (("Condutas:", "plano_anterior"), ("Impressão diagnóstica:", "impressao_anterior"),
                              ("Laboratório:", "laboratorio_anterior"), ("Exame físico:", "exame_fisico")):
            for seguinte in (["Dispositivos:", "IOT - Não."], ["Uso:", "NPT: Não."]):
                with self.subTest(titulo, seguinte=seguinte[0]):
                    l, avisos = ler("HMA: tosse há 5 dias.", titulo, "Texto da história.", "Peso: 70 kg", *seguinte)
                    self.assertEqual(l[bloco], ["Texto da história.", "Peso: 70 kg"])
                    self.assertEqual(len(avisos), 1, avisos)
                    for trecho in (bloco, seguinte[0], "Texto da história.", "Peso: 70 kg"):
                        self.assertIn(trecho, avisos[0])

    def test_rotulo_de_bloco_fixo_dentro_do_bloco_do_dia_avisa(self):  # mesmo sem Dispositivos nem Uso no documento
        for titulo, bloco in (("Condutas:", "plano_anterior"), ("Impressão:", "impressao_anterior"),
                              ("Laboratório:", "laboratorio_anterior"), ("Exame físico:", "exame_fisico")):
            for linha in ("Alergias: Dipirona", "MUC: Losartana.", "Peso: 70 kg | Alergias: Dipirona"):
                with self.subTest(titulo, linha=linha):
                    l, avisos = ler("HMA: tosse há 5 dias.", titulo, "Texto da história.", linha)
                    self.assertEqual(l[bloco], ["Texto da história.", linha])
                    self.assertEqual(len(avisos), 1, avisos)
                    self.assertIn(bloco, avisos[0])
                    self.assertIn(f"'{linha}'", avisos[0])
                    self.assertNotIn("Texto da história.", avisos[0])
        _, avisos = ler("Condutas:", "AP: HAS.")
        self.assertTrue(any("'AP: HAS.'" in a for a in avisos), avisos)

    def test_blocos_do_dia_na_ordem_de_sempre_nao_avisam(self):
        _, avisos = ler("HMA: tosse.", "Dispositivos:", "IOT - Não.", "Exame físico:", "AP: MV+ bilateral.",
                        "ACV: RCR 2T. AP: MV+", "Uso:", "NPT: Não.", "Impressão:", "1. Pneumonia.", "Condutas:",
                        "- MUC: manter losartana.")
        self.assertEqual(avisos, [])

    def test_linha_solta_antes_de_qualquer_bloco_avisa(self):
        _, avisos = ler("Convênio fictício")
        self.assertTrue(any("Convênio fictício" in a for a in avisos), avisos)


# títulos que só abrem um bloco, e as linhas que viram nome, documento, data e internação
TITULOS = {"Dispositivos:", "Uso:", "Exames Complementares:", "Laboratório:", "Exame físico:", "Exame Físico Geral:",
           "Impressão / Problemas ativos:", "Plano terapêutico e Condutas:", "Condutas:", "Alergias:"}
ESTRUTURA = re.compile(r"\d{1,2} - (FULANO|PACIENTE|SEGUNDO)|EVOLUÇÃO (DIURNA|NOTURNA)|ADMISSÃO UTI|Paciente de \d+ anos, em")
# o que o leitor larga de propósito (muda a cada plantão), do título até a linha em branco
SECOES_LARGADAS = {"Sinais vitais + balanço 24 h:", "Sinais vitais 07 - 21 h + balanço 07 - 19 h:",
                   "Evolução / Eventos 24 h:", "Sinais Vitais admissão:"}
LINHAS_LARGADAS = re.compile(r"Admissão \(01/01/26\): chegou do PS|CLCR \(Cockcroft-Gault\): 46 ml/min$")
# linhas que viram campo ou objeto: compara as palavras e os números, sem o que é só forma
CHAVES_DO_USO = {"Drogas Vasoativas:": "dva", "Sedação:": "sedacao", "Antibióticos:": "antibioticos",
                 "=> Prévios:": "antibioticos_previos", "NPT:": "npt", "TNE:": "tne", "Hemocomponentes:": "hemocomponentes"}
COM_CAMPO = re.compile(r"(Peso|Altura|Composição corporal)\b|" + "|".join(CHAVES_DO_USO) + r"|.+ - (Sim|Não)\b")
SO_FORMA = {"sim", "não", "atual", "apenas", "a", "e", "i", "kg", "cm", "m", "aprox", "peso", "altura"}


def _palavras(txt):
    for rotulo, chave in CHAVES_DO_USO.items():
        txt = txt.replace(rotulo, chave)
    txt = re.sub(r"\bD\d+, ", "", re.sub(r"\b1,(\d\d) ?m\b", r"1\1 cm", txt))
    return {x.lower() for x in re.findall(r"\d+(?:[/,]\d+)*|[^\W\d]+", txt)} - SO_FORMA


def sem_destino(linhas):
    """As linhas que não estão em bloco nenhum da saída, nem em aviso, nem numa seção largada de propósito."""
    leitos, avisos = EA.ler(linhas)
    textos, campos = list(avisos), set()
    do_peso = _palavras(" ".join(a for a in avisos if "linha do peso" in a))  # o aviso cita só o que não foi lido
    for l in leitos.values():
        textos += [x for v in l.values() if isinstance(v, list) for x in v if isinstance(x, str)]
        textos += [l.get("alergia", ""), l["nome"]]
        campos |= _palavras(json.dumps([l["dispositivos"], l["uso"], l.get("peso_kg"), l.get("altura_cm")],
                                       ensure_ascii=False))
    perdidas, largando, passou_dos_fixos = [], False, False
    for linha in (x.strip() for x in linhas):
        passou_dos_fixos = passou_dos_fixos or linha in ("Dispositivos:", "Uso:")
        largando = bool(linha) and (largando or passou_dos_fixos and linha in SECOES_LARGADAS)
        if not linha or largando or linha in TITULOS or ESTRUTURA.match(linha) or LINHAS_LARGADAS.match(linha):
            continue
        for item in linha.split(" || "):  # itens do Uso na mesma linha
            conteudo = re.sub(r"^(\d{1,2}\s*[.)-]\s+|- )", "", item)
            conteudo = re.sub(r"^(Dispositivos|Exames Complementares|Alergias( medicamentosas)?|ALERGIAS): ", "", conteudo)
            item = re.sub(r"\| IMC \d+", "", item)  # conta, sai de propósito
            lidas = campos | (do_peso if item.startswith(("Peso", "Altura")) else set())
            if not any(conteudo in t for t in textos) and not (COM_CAMPO.match(item) and _palavras(item) <= lidas):
                perdidas.append(item)
    return perdidas


SUBTITULOS = ("Evolução:", "Evolução na enfermaria:", "Evolução / Eventos:", "Eventos:", "Intercorrências:",
              "Terapias vigentes:", "Sinais vitais:", "Sinais vitais na chegada ao PS:", "Hipóteses:")


class Conservacao(unittest.TestCase):
    """Toda linha não vazia tem destino: um bloco, um aviso que a cita, ou uma seção que muda a cada plantão."""

    def documentos(self):
        arquivos = sorted(x for x in FIXTURES.iterdir() if re.search("evolucao|admissao", x.name))
        self.assertGreaterEqual(len(arquivos), 2)
        return {x.name: EA.linhas_do_arquivo(x) for x in arquivos}

    def test_nas_fixtures(self):
        for nome, linhas in self.documentos().items():
            with self.subTest(nome):
                self.assertEqual(sem_destino(linhas), [])

    def test_com_subtitulo_ou_frase_solta_em_qualquer_ponto_dos_blocos_fixos(self):
        for nome, linhas in self.documentos().items():
            fim = next(i for i, x in enumerate(linhas) if x.strip() in SECOES_LARGADAS)
            for solta in [["Frase solta fictícia."], ["", "Frase solta fictícia."], ["1 - Frase solta fictícia."],
                          ["Sinais vitais estáveis na frase fictícia."], ["Laboratório normal na frase fictícia."],
                          ["Alergia a droga fictícia: urticária"], ["Alergia a droga fictícia:"],
                          ["Peso: 70 kg (frase solta fictícia)"],
                          *([x, "Frase solta fictícia."] for x in SUBTITULOS)]:
                for i in range(2, fim):
                    with self.subTest(nome, solta=solta, antes_de=linhas[i]):
                        self.assertEqual(sem_destino(linhas[:i] + solta + linhas[i:]), [])

    def test_nos_casos_curtos(self):
        evolucao, admissao = "EVOLUÇÃO DIURNA UTI 2 01/01/26", "ADMISSÃO UTI 2 - 01/01/26"
        abertura = "Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:"
        historia, fim = ["HMA: tosse.", "AP: HAS."], ["Dispositivos:", "IOT - Não.", "Uso:", "NPT: Não."]
        vitais = ["Sinais vitais + balanço 24 h:", "PAS: 132 - 88 mmHg", ""]
        casos = {
            "duas seções soltas na história": [*historia, "Evolução:", "Choque em 20/12.", "", "Intercorrências:",
                                               "Intubado em 21/12.", *fim],
            "subtítulo com notícia dentro": ["HMA: tosse.", "Evolução para choque em 20/12:", "Noradrenalina.", *fim],
            "sinais vitais da chegada com dado": ["HMA: tosse.", "Sinais vitais na chegada ao PS:", "PA 80 x 40", *fim],
            "sem Dispositivos nem Uso": ["HMA: tosse.", "Evolução:", "Choque em 20/12."],
            "evolução logo depois do título": ["Evolução:", "Choque em 20/12.", "Condutas:", "- Dieta"],
            "história depois do Uso": [*fim, "HMA: tosse.", "Evolução:", "Choque.", "Eventos:", "Intubado.",
                                       "Exame físico:", "BEG"],
            "bloco fixo depois dos eventos": [*fim, "Exame físico:", "BEG", "Evolução:", "Choque.", "AP: HAS."],
            "subtítulo dentro dos exames": [*fim, "Exames Complementares:", "- TC (01/01/26): AVC.",
                                            "Evolução tomográfica:", "- TC (02/01/26): estável."],
            "frase nos exames": [*fim, "Exames Complementares:", "- a", "Sinais vitais estáveis durante a TC.",
                                 "Sinais vitais 2 h depois da TC estáveis.", "- TC (01/01/26): AVC."],
            "frase nos dispositivos e no uso": ["Dispositivos:", "Sinais vitais estáveis na passagem.", "IOT - Não.",
                                                "Uso:", "Sinais vitais estáveis sem droga.", "NPT: Não."],
            "lista numerada com hífen": [abertura, "1 - DPOC", "2 - HAS", "10-12 dias de febre", *fim, "Condutas:",
                                         "1 - Dieta"],
            "seção desconhecida depois dos vitais": [*fim, *vitais, "Hipóteses:", "Sepse", "Embolia"],
            "laboratório numa linha depois dos vitais": [*fim, *vitais, "Laboratório: HB: 10 g/dl", "CR: 1,2 mg/dl"],
            "seções numa linha depois dos vitais": [*fim, *vitais, "Exame físico: BEG", "Impressão: sepse",
                                                    "Condutas: dieta"],
            "título sem dois-pontos depois dos vitais": [*fim, *vitais, "Exame físico", "BEG, corado", "Condutas",
                                                         "Manter dieta"],
            "exames numa linha depois dos vitais": [*fim, *vitais, "Exames Complementares: - RX (01/01/26): normal."],
            "linha sem rótulo": ["Convênio fictício", "Chegou de ambulância.", *fim],
            "agente no rótulo da alergia": ["HMA: tosse.", "Alergia a dipirona: urticária", *fim],
            "agente entre parênteses no rótulo": ["HMA: tosse.", "Alergias (dipirona): choque anafilático", *fim],
            "agente e nada depois dos dois-pontos": ["HMA: tosse.", "ALERGIA A DIPIRONA:", *fim],
            "agente no rótulo depois das alergias": ["Alergias medicamentosas: AAS", "Alergia a dipirona: urticária", *fim],
            "texto entre parênteses no peso": ["AP: HAS.", "Peso: 70 kg (alérgico a dipirona)", *fim],
            "texto entre parênteses no IMC": ["AP: HAS.", "Peso: 70 kg | IMC 24 (alérgico a dipirona)", *fim],
            "texto entre parênteses antes do valor": ["AP: HAS.", "Altura: 170 cm | Peso (alérgico a dipirona): 70 kg", *fim],
            "eventos sem Dispositivos nem Uso": ["HMA: febre.", "Eventos das últimas 24 h:", "Parada revertida.",
                                                 "Exame físico:", "BEG"],
            "vitais e eventos sem Dispositivos nem Uso": ["HMA: febre.", *vitais, "Evolução / Eventos 24 h:",
                                                          "Parada revertida.", "", "Exame físico:", "BEG"],
            "título do laboratório com notícia": [*fim, *vitais, "Laboratório 30/12 com potássio 6,8 na urgência:",
                                                  "CR: 1,2 mg/dl"],
            "medida sem valor": ["AP: HAS.", "Composição corporal:", *fim],
        }
        for nome, linhas in casos.items():
            for titulo in (evolucao, admissao):
                with self.subTest(nome, titulo=titulo):
                    self.assertEqual(sem_destino(["05 - FULANO", titulo, *linhas]), [])
        for nome, linhas in {
                "antes do primeiro leito": ["Passagem fictícia", "05 - FULANO", evolucao, *historia],
                "leito repetido": ["05 - FULANO", evolucao, "HMA: tosse.", *fim, "05 - FULANO", evolucao, "HMA: febre."],
                "nenhum leito": ["Passagem fictícia"],
                "texto a mais no cabeçalho": ["05 - FULANO - alérgico a dipirona", evolucao + " em isolamento"],
                "admissão que não é o retrato": ["05 - FULANO", admissao, "Admissão na enfermaria: pneumonia.",
                                                 "Admissão (01/01/26): chegou do PS.", "Admissão (10/11/25): IAM."]}.items():
            with self.subTest(nome):
                perdidas = sem_destino(linhas)
                self.assertEqual(perdidas, [])
        # a linha que casa com o cabeçalho e o título não é conferida acima
        avisos = " ".join(EA.ler(["05 - FULANO - alérgico a dipirona", evolucao + " em isolamento"])[1])
        self.assertIn("alérgico a dipirona", avisos)
        self.assertIn("em isolamento", avisos)

    def test_subtitulo_solto_na_historia_avisa_com_o_texto(self):
        for titulo in SUBTITULOS[:-1]:
            with self.subTest(titulo):
                l, avisos = ler("HMA: tosse.", titulo, "Evoluiu com choque séptico em 20/12.", "Intubado em 21/12.",
                                "Dispositivos:", "IOT - Não.")
                self.assertEqual((l["historia"], l["dispositivos"]), (["HMA: tosse."], [{"nome": "IOT"}]))
                self.assertEqual(len(avisos), 1, avisos)
                for trecho in (titulo, "Evoluiu com choque séptico em 20/12.", "Intubado em 21/12."):
                    self.assertIn(f"'{trecho}'", avisos[0])

    def test_o_que_muda_a_cada_plantao_sai_sem_aviso_depois_dos_blocos_fixos(self):
        for vitais in ("Sinais vitais + balanço 24 h:", "Sinais vitais 07 - 19 h:", "Sinais Vitais + Balanço (07 - 19 h):"):
            for eventos in ("Evolução / Eventos 24 h:", "Evolução:", "Eventos nas últimas 24 h:", "Intercorrências do plantão:"):
                with self.subTest(vitais, eventos=eventos):
                    _, avisos = ler("HMA: tosse.", "Dispositivos:", "IOT - Não.", "Uso:", "NPT: Não.", vitais,
                                    "FC: 90 - 80 bpm", "Laboratório:", "HB: 10 g/dl", "Terapias vigentes:", "Dieta oral",
                                    "Exame físico:", "BEG", eventos, "Sem intercorrências.")
                    self.assertEqual(avisos, [])

    def test_sem_dispositivos_nem_uso_o_que_se_larga_da_historia_vira_aviso(self):
        for titulo in ("Eventos das últimas 24 h:", "Sinais vitais + balanço 24 h:"):
            with self.subTest(titulo):
                l, avisos = ler("HMA: febre.", titulo, "Parada revertida.", "Exame físico:", "BEG")
                self.assertEqual((l["historia"], l["exame_fisico"]), (["HMA: febre."], ["BEG"]))
                self.assertEqual(len(avisos), 1, avisos)
                self.assertIn(f"'{titulo}'; 'Parada revertida.'", avisos[0])
        _, avisos = ler("Alergias: Nega", "Eventos das últimas 24 h:", "Parada revertida.", "Exame físico:", "BEG")
        self.assertTrue(any("'Parada revertida.'" in a for a in avisos), avisos)
        # o Word do motor sem Dispositivos: os sinais vitais vêm logo depois das alergias
        self.assertEqual(ler("Alergias: Nega", "Sinais vitais + balanço 24 h:", "FC: 90 - 80 bpm")[1], [])
        # os eventos depois do exame físico já não são da história
        self.assertEqual(ler("HMA: febre.", "Exame físico:", "BEG", "Evolução / Eventos 24 h:", "Sem queixas.")[1], [])

    def test_frase_com_sinais_vitais_nao_fecha_o_bloco(self):
        exames = ["- a", "Sinais vitais estáveis durante a TC.", "Sinais vitais 2 h depois da TC estáveis.",
                  "- TC (01/01/26): AVC."]
        l, avisos = ler("Exames Complementares:", *exames)
        self.assertEqual((l["exames_complementares"], avisos), (exames, []))
        l, _ = ler("Uso:", "Sinais vitais estáveis sem droga.", "NPT: Não.")
        self.assertEqual((l["uso"], l["uso_nao_lido"]), ({"npt": False}, ["Sinais vitais estáveis sem droga."]))

    def test_titulo_dos_sinais_vitais_sem_dois_pontos_no_fim_fecha_o_bloco(self):
        for titulo in ("Sinais vitais", "Sinais vitais + balanço", "Sinais vitais e balanço 24 h", "Sinais vitais 07 - 19 h",
                       "Sinais vitais 07 - 21 h + balanço 07 - 19 h", "Sinais vitais: FC 90 bpm",
                       "SINAIS VITAIS 24 H - PAS: 132 - 88 mmHg"):
            with self.subTest(titulo):
                l, avisos = ler("Exames Complementares:", "- a", titulo, "FR: 20 rpm", "Exame físico:", "BEG")
                self.assertEqual((l["exames_complementares"], l["exame_fisico"]), (["- a"], ["BEG"]))
                self.assertIn(titulo, avisos[0])
        l, _ = ler("Exames Complementares:", "- a", "Sinais vitais admissão", "FR: 20 rpm", titulo="ADMISSÃO UTI 2 - 01/01/26")
        self.assertEqual(l["exames_complementares"], ["- a"])

    def test_titulo_do_laboratorio_com_data_hora_ou_dia_nao_avisa(self):
        for titulo in ("Laboratório 24h:", "Laboratório 24 hs:", "Laboratório (30/12 6h):", "Laboratório (30/12 06h):",
                       "Laboratório (30/12/25 - 05h):", "Laboratório (30/12/25 - D3):"):
            with self.subTest(titulo):
                l, avisos = ler("Dispositivos:", "IOT - Não.", titulo, "HB: 10 g/dl", "Exame físico:", "BEG")
                self.assertEqual((l["laboratorio_anterior"], avisos), (["HB: 10 g/dl"], []))
        for titulo in ("Laboratório 30/12 com potássio 6,8:", "Laboratório 24h com K 6,8:", "Laboratório 30/12 D-dímero 3:"):
            with self.subTest(titulo):
                _, avisos = ler("Dispositivos:", "IOT - Não.", titulo, "HB: 10 g/dl", "Exame físico:", "BEG")
                self.assertTrue(any(titulo in a for a in avisos), avisos)

    def test_prosa_com_laboratorio_nos_eventos_nao_avisa(self):
        for secao in ("Evolução / Eventos 24 h:", "Sinais vitais + balanço 24 h:"):
            for frase in ("Laboratório com melhora da função renal.", "Laboratório coletado às 06:00, sem piora."):
                with self.subTest(secao, frase=frase):
                    self.assertEqual(ler("Dispositivos:", "IOT - Não.", secao, frase)[1], [])
        for titulo in ("Laboratório: HB: 10 g/dl", "Laboratório (01/01 05:40): HB: 10 g/dl", "Laboratório do dia:",
                       "Exames laboratoriais: HB: 10 g/dl"):
            with self.subTest(titulo):
                _, avisos = ler("Dispositivos:", "IOT - Não.", "Sinais vitais + balanço 24 h:", titulo, "CR: 1,2 mg/dl")
                self.assertEqual(len(avisos), 1, avisos)
                self.assertIn(titulo, avisos[0])
                self.assertIn("CR: 1,2 mg/dl", avisos[0])


class LeitoDeUmDigito(unittest.TestCase):
    def test_vira_dois_digitos(self):
        for seguinte in ("EVOLUÇÃO DIURNA UTI 2 01/01/26",
                         "60M  ·  D3 UTI  ·  Evolução diurna UTI 2  ·  01/01/2026",
                         "Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:"):
            with self.subTest(seguinte):
                leitos, _ = EA.ler(["7 - FULANO", "", seguinte, "Exame físico:", "BEG"])
                self.assertEqual((list(leitos), leitos["07"]["nome"]), (["07"], "FULANO"))

    def test_antes_do_titulo_do_documento_vale_o_nome_em_qualquer_forma(self):
        for cabecalho, nome in (("7 - Beltrano de Tal", "Beltrano de Tal"),
                                ("7 - BELTRANO DE TAL (B.T.)", "BELTRANO DE TAL"),
                                ("7 - BELTRANO, 60 ANOS", "BELTRANO")):
            for titulo in ("EVOLUÇÃO DIURNA UTI 2 01/01/26", "EVOLUÇÃO NOTURNA - 01/01/26 - UTI 2",
                           "ADMISSÃO UTI 2 - 01/01/26 NOTURNO", "EVOLUÇÃO 01/01/26"):
                with self.subTest((cabecalho, titulo)):
                    leitos, _ = EA.ler(["05 - FULANO", "EVOLUÇÃO DIURNA UTI 2 01/01/26", "Alergias: Nega", "",
                                        cabecalho, "", titulo, "Alergias: Dipirona", "Dispositivos:", "IOT - Não."])
                    self.assertEqual(list(leitos), ["05", "07"])
                    self.assertEqual((leitos["05"]["alergia"], leitos["05"]["dispositivos"]), ("Nega", []))
                    self.assertEqual((leitos["07"]["nome"], leitos["07"]["alergia"], leitos["07"]["dispositivos"]),
                                     (nome, "Dipirona", [{"nome": "IOT"}]))

    def test_item_de_lista_antes_de_secao_ou_de_texto_sobre_a_evolucao_nao_e_leito(self):
        for item, seguinte in (("2 - Hipertensão arterial", "ADMISSÃO"),
                               ("2 - Hipertensão arterial", "ADMISSÃO (30/12/25)"),
                               ("6 - Extremidades sem edema", "EVOLUÇÃO / EVENTOS 24 H"),
                               ("2 - Reavaliar a dor", "3 - Rever na evolução noturna")):
            with self.subTest(item):
                leitos, _ = EA.ler(["05 - FULANO", "EVOLUÇÃO DIURNA UTI 2 01/01/26", "Condutas:", item, seguinte])
                self.assertEqual(list(leitos), ["05"])

    def test_lista_em_maiusculas_antes_de_um_titulo_nao_e_leito(self):
        abertura = "Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:"
        for linhas, campos in (
                (("Alergias:", "1 - DIPIRONA", "2 - AAS", "Dispositivos:", "IOT - Não."),
                 {"alergia": "DIPIRONA; AAS", "dispositivos": [{"nome": "IOT"}]}),
                (("MUC:", "1 - AAS", "Alergias:", "Dipirona"), {"muc": ["MUC:", "1 - AAS"], "alergia": "Dipirona"}),
                (("Antecedentes:", "1 - HAS", "2 - DPOC", "MUC:", "AAS"),
                 {"antecedentes": ["Antecedentes:", "1 - HAS", "2 - DPOC"], "muc": ["MUC:", "AAS"]}),
                (("Condutas:", "1 - DIETA", "Evolução / Eventos 24 h:"), {"plano_anterior": ["1 - DIETA"]}),
                (("Condutas:", "1 - DIETA", "Rever na evolução noturna"),
                 {"plano_anterior": ["1 - DIETA", "Rever na evolução noturna"]}),
                ((abertura, "1 - SEPSE", "de foco urinário", "2 - HAS", "Dispositivos:", "IOT - Não."),
                 {"problemas": ["SEPSE", "de foco urinário", "HAS"], "dispositivos": [{"nome": "IOT"}]})):
            with self.subTest(linhas):
                leitos, _ = EA.ler(["05 - FULANO", "EVOLUÇÃO DIURNA UTI 2 01/01/26", *linhas])
                self.assertEqual(list(leitos), ["05"])
                self.assertEqual({c: leitos["05"].get(c) for c in campos}, campos)

    def test_linha_com_cara_de_leito_antes_de_titulo_que_nao_abre_avisa(self):
        for titulo in ("EVOLUÇÃO", "Evolução diurna Uti 2 01/01/26"):
            with self.subTest(titulo):
                leitos, avisos = EA.ler(["05 - FULANO", "EVOLUÇÃO DIURNA UTI 2 01/01/26", "Condutas:", "1. Dieta", "",
                                         "7 - CICLANO", "", titulo, "Exame físico:", "BEG"])
                self.assertEqual(list(leitos), ["05"])
                self.assertEqual(len([a for a in avisos if a.startswith("L05:") and "'7 - CICLANO'" in a]), 1, avisos)
        _, avisos = EA.ler(["7 - CICLANO", "EVOLUÇÃO", "BEG"])  # sem leito nenhum antes
        self.assertTrue(any("'7 - CICLANO'" in a for a in avisos), avisos)

    def test_leito_aberto_e_lista_comum_nao_dao_o_aviso_de_leito(self):
        _, avisos = EA.ler(["7 - CICLANO", "EVOLUÇÃO DIURNA UTI 2 01/01/26", "Condutas:", "1 - DIETA", "2 - SEDAÇÃO"])
        self.assertFalse(any("cara de leito" in a for a in avisos), avisos)

    def test_lista_numerada_com_hifen_nao_e_leito(self):
        l, _ = ler("Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:", "1 - DPOC", "2 - HAS",
                   "Dispositivos:", "IOT - Não.", "Plano terapêutico e Condutas:", "1 - Suspendo Rocefin", "2 - DIETA")
        self.assertEqual((l["problemas"], l["dispositivos"]), (["DPOC", "HAS"], [{"nome": "IOT"}]))
        self.assertEqual(l["plano_anterior"], ["1 - Suspendo Rocefin", "2 - DIETA"])


class LerAdmissao(unittest.TestCase):
    def test_a_nota_de_admissao_da_os_blocos_da_evolucao(self):
        leitos, avisos = EA.ler(EA.linhas_do_arquivo(ADMISSAO))
        l = leitos["98"]
        self.assertEqual(avisos, [])
        self.assertEqual((l["documento"], l["data"], l["admissao_uti"]), ("admissão", "01/01/26", "01/01/2026"))
        self.assertEqual(l["historia"], ["HPMA: febre e disúria há 3 dias; procurou o PS em 31/12/25."])
        self.assertEqual(l["antecedentes"], ["Antecedentes: HAS, DM2."])
        self.assertEqual((l["alergia"], l["peso_kg"], l["altura_cm"]), ("nega", 70, 165))
        self.assertEqual(l["dispositivos"][1], {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"})
        self.assertEqual(l["uso"]["antibioticos"], [{"nome": "Ceftriaxona", "inicio": "31/12/25"}])
        self.assertEqual(l["exames_complementares"], ["- Urina I (01/01/26): leucocitúria, nitrito positivo."])
        self.assertEqual([x.split(":")[0] for x in l["exame_fisico"]],
                         ["- Pele e mucosas", "- Sistema Nervoso Central", "- Sistema CardioVascular",
                          "- Sistema Respiratório", "- Sistema Digestório", "- MMSS | MMII"])
        self.assertNotIn("112 bpm", json.dumps(l, ensure_ascii=False))  # os sinais vitais da chegada ficam de fora
        self.assertNotIn("chegou do PS", json.dumps(l, ensure_ascii=False))  # o retrato da chegada também

    def test_titulo_com_barra_e_turno(self):
        l, avisos = ler("Admissão (31/12/25):", "Chegou em ar ambiente.", "HPMA: febre.",
                        "Exame Físico Geral:", "- Pele e mucosas: corado.", titulo="ADMISSÃO UTI 2 - 31/12/25 NOTURNO")
        self.assertEqual((l["documento"], l["data"], l["admissao_uti"]), ("admissão", "31/12/25", "31/12/2025"))
        self.assertEqual((l["historia"], l["exame_fisico"]), (["HPMA: febre."], ["- Pele e mucosas: corado."]))
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn("Chegou em ar ambiente.", avisos[0])

    def test_o_que_sai_junto_do_retrato_da_chegada_vira_aviso(self):
        l, avisos = ler("Admissão (31/12/25): chegou do PS.", "Sonolento, PAM 66 mmHg.", "Febre há 3 dias em casa.",
                        "HPMA: tosse.", titulo="ADMISSÃO UTI 2 - 31/12/25 NOTURNO")
        self.assertEqual(l["historia"], ["HPMA: tosse."])
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn("Sonolento, PAM 66 mmHg.", avisos[0])
        self.assertIn("Febre há 3 dias em casa.", avisos[0])
        self.assertNotIn("chegou do PS", avisos[0])

    def test_o_admitido_na_vespera_passa_do_primeiro_para_o_segundo_dia(self):
        leitos, _ = EA.ler(EA.linhas_do_arquivo(ADMISSAO))
        for data, dia in (("01/01/2026", "D1 UTI"), ("02/01/2026", "D2 UTI")):
            with self.subTest(data):
                plantao, avisos = motor.preparar({
                    "meta": {"data": data, "turno": "diurno"},
                    "leitos": [{"leito": "98", "admissao_uti": leitos["98"]["admissao_uti"]}]})
                self.assertEqual((plantao["leitos"][0]["dia_uti"], avisos), (dia, []))

    def test_o_dia_de_uti_vem_da_admissao_ou_da_abertura(self):
        self.assertNotIn("admissao_uti", ler("HMA: febre.")[0])

    def test_a_admissao_na_uti_sai_do_dia_da_abertura(self):
        for dia, titulo, admissao in (("5º", "EVOLUÇÃO DIURNA UTI 2 31/12/25", "27/12/2025"),
                                      ("1º", "EVOLUÇÃO DIURNA UTI 2 31/12/25", "31/12/2025"),
                                      ("3o", "EVOLUÇÃO NOTURNA UTI 2 01/01/26", "30/12/2025")):
            for internacao in ("internação UTI devido quadro", "re-internação em UTI por quadro"):
                with self.subTest(dia=dia, internacao=internacao):
                    l, avisos = ler(f"Paciente de 70 anos, em {dia} dia de {internacao} de:", "1. Sepse", titulo=titulo)
                    self.assertEqual((l["admissao_uti"], avisos), (admissao, []))

    def test_dia_ilegivel_na_abertura_avisa(self):
        l, avisos = ler("Paciente de 70 anos, em ?º dia de internação em UTI por quadro de:", "1. Sepse")
        self.assertNotIn("admissao_uti", l)
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn("dia de UTI ilegível na abertura", avisos[0])
        l, _ = ler("Paciente de 70 anos, em 2º dia de internação em UTI por quadro de:", "1. Sepse", titulo="EVOLUÇÃO")
        self.assertNotIn("admissao_uti", l)  # sem a data do documento, que tem o aviso dela

    def test_ordem_dos_antecedentes_da_fonte(self):
        l, _ = ler("Alergias: nega", "AP: HAS.", "MUC: Losartana.", "Peso: 70 kg", "HMA: febre.")
        self.assertEqual(l["ordem_antecedentes"], ["alergia", "antecedentes", "muc", "peso_kg", "historia"])
        self.assertEqual(motor.fixos.antecedentes(l), ["Alergias: nega", "AP: HAS.", "MUC: Losartana.", "Peso: 70 kg",
                                                       "HMA: febre."])
        for linhas in (("HMA: febre.", "AP: HAS.", "Peso: 70 kg", "MUC: AAS.", "Alergias: nega"),
                       ("HMA: febre.", "MUC: AAS."), ("HMA: febre.", "AP: HAS | Altura: 172 cm", "MUC: AAS."),
                       # o peso no bloco dos sinais vitais (evoluções de antes de 24/12/2026) não é a ordem dos antecedentes
                       ("AP: HAS.", "Alergias: nega", "Uso:", "NPT: Não.", "Sinais vitais + balanço 24 h:",
                        "Peso: 70 kg", "FC: 90 - 80 bpm")):  # a ordem do BRIEFING não precisa do campo
            self.assertNotIn("ordem_antecedentes", ler(*linhas)[0])


class LerEvolucao(unittest.TestCase):
    def test_o_nome_sai_do_cabecalho_do_leito(self):
        for cabecalho, nome in (("LEITO 03 — BELTRANO FICTÍCIO — D2 UTI", "BELTRANO FICTÍCIO"),
                                ("LEITO 03 — BELTRANO FICTÍCIO (B.F.) — D2 UTI — 01/01/2026 diurno",
                                 "BELTRANO FICTÍCIO"),
                                ("03 - FULANO FICTÍCIO", "FULANO FICTÍCIO"),
                                ("LEITO 03 – ANA SOUZA-LIMA, 60 anos", "ANA SOUZA-LIMA"),
                                ("LEITO 03: ANA SOUZA 60F", "ANA SOUZA"),
                                ("LEITO 03", ""), ("LEITO 03 — ? — D2 UTI", ""),
                                ("LEITO 03 — D2 UTI", ""), ("LEITO 03 — D? UTI", "")):  # o dia de UTI não é nome
            with self.subTest(cabecalho):
                leitos, _ = EA.ler([cabecalho, "Exame físico:", "BEG"])
                self.assertEqual(leitos["03"]["nome"], nome)

    def test_o_nome_sai_de_qualquer_ponto_do_cabecalho(self):
        for cabecalho, nome in (("LEITO 03 | JOSE PEREIRA", "JOSE PEREIRA"),
                                ("LEITO 03 (JOSE PEREIRA)", "JOSE PEREIRA"),
                                ("LEITO 03, JOSE PEREIRA", "JOSE PEREIRA"),
                                ("LEITO 03 / JOSE PEREIRA", "JOSE PEREIRA"),
                                ("LEITO 03 — 60 anos JOSE PEREIRA", "JOSE PEREIRA"),
                                ("LEITO 03 — 60a 3m, M, JOSE PEREIRA", "JOSE PEREIRA"),
                                ("LEITO 03 — UTI 2 JOSE PEREIRA", "JOSE PEREIRA"),
                                ("LEITO 03 — D2 UTI — JOSE PEREIRA — 01/01/2026", "JOSE PEREIRA"),
                                ("LEITO 03 — UTI 2 — M. SILVA", "M. SILVA"),  # inicial não é sexo
                                ("LEITO 03 — Nome: MARIA SILVA", "MARIA SILVA"),
                                ("LEITO 03 — Paciente: MARIA SILVA, 60 anos", "MARIA SILVA"),
                                ("LEITO 03 — 60F — Nome do paciente: MARIA SILVA", "MARIA SILVA"),
                                ("03 - Paciente: MARIA SILVA", "MARIA SILVA"),
                                ("LEITO 03 — PACIENTE FICTÍCIO", "PACIENTE FICTÍCIO"),  # sem ":" não é rótulo
                                ("LEITO 03 — Nome: ", ""), ("LEITO 03 — UTI 2 — 60 anos", ""),
                                ("LEITO 03 — D2 UTI — 01/01/2026 diurno", ""),
                                ("LEITO 03 — ? — D2 UTI — 01/01/2026 noturno", "")):
            with self.subTest(cabecalho):
                leitos, _ = EA.ler([cabecalho, "Exame físico:", "BEG"])
                self.assertEqual(leitos["03"]["nome"], nome)

    def test_peso_da_linha_do_bloco(self):
        texto = """LEITO 11 — FULANA
Sinais vitais + balanço 24 h:
Peso: 66,5 kg | Altura: 153 cm | Peso predito: 46 kg (VC 6 - 8 ml/kg: 276 - 368 ml)
LEITO 12 — BELTRANA
Peso: 70 kg
LEITO 13 — SICRANA
Peso: 81 kg (balança, leito, 30/10/2026) | Altura: 160 cm
"""
        leitos, _ = EA.ler(texto.splitlines())
        self.assertEqual((leitos["11"]["peso_kg"], leitos["11"]["altura_cm"]), (66.5, 153))
        self.assertEqual(leitos["12"]["peso_kg"], 70)  # 29/11/2026: só o kg já passa adiante
        self.assertNotIn("altura_cm", leitos["12"])
        # evolução de antes de 23/12/2026: a fonte e a data entre parênteses são lidas e largadas
        self.assertEqual((leitos["13"]["peso_kg"], leitos["13"]["altura_cm"]), (81, 160))
        for l in leitos.values():
            self.assertNotIn("peso", l)

    def test_linha_que_comeca_com_peso_no_exame_e_no_plano_nao_some(self):  # revisão de 23/12/2026
        texto = """LEITO 11 — FULANA
Sinais vitais + balanço 24 h:
Peso: 82 kg | Altura: 160 cm
Exame físico:
Peso: 82 kg, edema 3+/4+ em MMII
Plano terapêutico e Condutas:
Peso: 82 kg (ganho de 6 kg): furosemida 40 mg EV; suspendo Tramal
"""
        leitos, _ = EA.ler(texto.splitlines())
        self.assertEqual(leitos["11"]["exame_fisico"], ["Peso: 82 kg, edema 3+/4+ em MMII"])
        self.assertEqual(leitos["11"]["plano_anterior"],
                         ["Peso: 82 kg (ganho de 6 kg): furosemida 40 mg EV; suspendo Tramal"])
        self.assertEqual((leitos["11"]["peso_kg"], leitos["11"]["altura_cm"]), (82, 160))

    def test_formato_da_admissao_e_varios_leitos(self):
        texto = """02 - FULANO FICTÍCIO
ADMISSÃO UTI 2 - 10-10-26
Exame Físico Geral:
- Geral: REG, corado.
- Sistema Nervoso Central: ECG 15.
Plano terapêutico e Condutas:
1. Infeccioso:
- Suspendo Rocefin;
LEITO 03 — BELTRANO FICTÍCIO — D2 UTI
Exame físico:
Neurológico: RASS 0.
Impressão / Problemas ativos:
1. Pneumonia.
"""
        leitos, avisos = EA.ler(texto.splitlines())
        self.assertEqual(leitos["02"]["exame_fisico"], ["- Geral: REG, corado.", "- Sistema Nervoso Central: ECG 15."])
        self.assertEqual(leitos["02"]["plano_anterior"], ["1. Infeccioso:", "- Suspendo Rocefin;"])
        self.assertEqual(leitos["03"]["exame_fisico"], ["Neurológico: RASS 0."])  # Impressão fecha a seção
        self.assertTrue(any("L03: plano" in a for a in avisos))

    def test_leito_repetido_no_arquivo_avisa(self):
        _, avisos = EA.ler(["05 - FULANO", "Exame físico:", "BEG", "05 - FULANO", "Exame físico:", "REG"])
        self.assertTrue(any("L05" in a and "duas vezes" in a for a in avisos), avisos)

    def test_nada_reconhecido(self):
        _, avisos = EA.ler(["texto solto"])
        self.assertTrue(any("nenhum leito" in a for a in avisos))

    def test_txt_salvo_no_windows_nao_derruba(self):  # PENDENTE §2, conferido em 11/11/2026
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "evolucao.txt"
            arq.write_bytes("LEITO 05\nExame físico:\nBEG, corado, hidratado\n".encode("cp1252"))
            linhas = EA.linhas_do_arquivo(arq)
        self.assertIn("Exame físico:", linhas)

    def test_txt_utf8_com_bom_do_bloco_de_notas_le_o_primeiro_leito(self):
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "evolucao.txt"
            arq.write_bytes("LEITO 05\nExame físico:\nBEG\n".encode("utf-8-sig"))
            linhas = EA.linhas_do_arquivo(arq)
        self.assertEqual(linhas[0], "LEITO 05")


if __name__ == "__main__":
    unittest.main()
