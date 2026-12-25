# -*- coding: utf-8 -*-
"""Blocos fixos da evolução (fixos.py): cabeçalho, abertura, antecedentes, dispositivos, uso e exames complementares.
Rodar: python3 -m unittest discover -s tests"""
import copy
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import motor  # noqa: E402

F = motor.fixos
META = {"unidade": "UTI 2", "data": "01/01/2026", "turno": "diurno", "janela": "24 h", "data_prescricao": "01/01"}
DATA = META["data"]
# o leito do exemplo na versão 2 do contrato: só os blocos fixos
LEITO = {
    "leito": "99", "nome": "PACIENTE FICTÍCIO DE EXEMPLO", "idade_sexo": "60M", "dia_uti": "D3 UTI",
    "admissao_uti": "30/12/2025", "peso_kg": 70, "altura_cm": 172, "alergia": "Dipirona",
    "problemas": ["Choque séptico de foco pulmonar", "=> Pneumonia comunitária grave", "LRA KDIGO I", "HAS"],
    "historia": ["HMA: Tosse produtiva e febre há 5 dias; admitido em 30/12/25 com hipotensão e hipoxemia."],
    "antecedentes": ["AP: HAS."],
    "muc": ["MUC: Losartana 50 mg 12/12 h."],
    "dispositivos": [
        {"nome": "IOT"},
        {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"},
        {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "01/01/26"},
        {"nome": "SVD", "inicio": "30/12/25"},
        {"nome": "SNE", "inicio": "30/12/25"},
    ],
    "uso": {"dva": ["Noradrenalina"], "sedacao": [],
            "antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"}, {"nome": "Azitromicina", "inicio": "30/12/25"}],
            "npt": False, "tne": True},
    "exames_complementares": ["- RX de tórax (30/12/25): consolidação em base direita."],
}
TEXTO = """99 - PACIENTE FICTÍCIO DE EXEMPLO
EVOLUÇÃO DIURNA UTI 2 01/01/26

Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:
1. Choque séptico de foco pulmonar
   => Pneumonia comunitária grave
2. LRA KDIGO I
3. HAS

HMA: Tosse produtiva e febre há 5 dias; admitido em 30/12/25 com hipotensão e hipoxemia.
AP: HAS.
Peso: 70 kg | Altura: 172 cm
MUC: Losartana 50 mg 12/12 h.
Alergias: Dipirona

Dispositivos:
IOT - Não.
CVC - Sim (VJID - 01/01/26)
Cateter arterial - Sim (radial E - 01/01/26)
SVD - Sim (30/12/25)
SNE - Sim (30/12/25)

Uso:
Drogas Vasoativas: Noradrenalina
Sedação: Não.
Antibióticos: Sim - Tazocin + Azitromicina (D2, I: 30/12/25 - Atual)
NPT: Não.
TNE: Sim.

Exames Complementares:
- RX de tórax (30/12/25): consolidação em base direita.

Evolução / Eventos 24 h:
"""


def com(**campos):
    return dict(copy.deepcopy(LEITO), **campos)


def uso(**itens):
    return F.uso({"uso": itens}, DATA)


class TextoDaEvolucao(unittest.TestCase):
    maxDiff = None

    def test_os_blocos_fixos_linha_a_linha(self):
        texto, avisos = motor.build({"meta": META, "leitos": [LEITO]})
        self.assertEqual(texto, TEXTO)
        self.assertEqual([a for a in avisos if "TEV" not in a], [])

    def test_secoes_por_id_na_ordem(self):
        leito = com(vitais={"PAS": [120, 110]}, laboratorio=["HB: 9 g/dl"], exame_fisico=["- Pele e mucosas: corado."],
                    evolucao=["Sem eventos."], impressao=["HAS: estável."], conduta=["1. Renal: diurese."])
        secoes = motor.compute_leito(leito, META)["secoes"]
        self.assertEqual([(i, t) for i, t, _ in secoes], [
            ("abertura", None), ("antecedentes", None), ("dispositivos", "Dispositivos:"), ("uso", "Uso:"),
            ("exames_complementares", "Exames Complementares:"), ("vitais", "Sinais vitais + balanço 24 h:"),
            ("laboratorio", "Laboratório:"), ("exame_fisico", "Exame físico:"),
            ("evolucao", "Evolução / Eventos 24 h:"), ("impressao", "Impressão / Problemas ativos:"),
            ("conduta", "Plano terapêutico e Condutas:")])

    def test_leito_sem_os_blocos_fixos_sai_sem_eles(self):
        r = motor.compute_leito({"leito": "01", "nome": "X", "idade_sexo": "60M", "dispositivos": "CVC VJID 01/01"}, META)
        self.assertEqual([i for i, _, _ in r["secoes"]], ["evolucao"])
        self.assertEqual(r["cabecalho"], ["01 - X", "EVOLUÇÃO DIURNA UTI 2 01/01/26"])


class Cabecalho(unittest.TestCase):
    def test_turno_unidade_e_data(self):
        for meta, titulo in ((META, "EVOLUÇÃO DIURNA UTI 2 01/01/26"),
                             (dict(META, turno="noturno", unidade="UTI 4"), "EVOLUÇÃO NOTURNA UTI 4 01/01/26"),
                             ({"data": "01/01/26"}, "EVOLUÇÃO 01/01/26"), ({}, "EVOLUÇÃO")):
            with self.subTest(meta=meta):
                self.assertEqual(F.cabecalho(LEITO, meta), ("99 - PACIENTE FICTÍCIO DE EXEMPLO", titulo))

    def test_leito_de_um_digito_e_nome_que_falta(self):
        self.assertEqual(F.cabecalho({"leito": "7", "nome": "FULANO"}, {})[0], "07 - FULANO")
        self.assertEqual(F.cabecalho({"leito": "07", "iniciais": "F.F."}, {})[0], "07 - F.F.")
        self.assertEqual(F.cabecalho({"leito": "07"}, {})[0], "07 - ?")


class Abertura(unittest.TestCase):
    def test_internacao_com_a_frase_da_fonte(self):
        self.assertEqual(F.abertura(com(internacao="re-internação em UTI"))[0],
                         "Paciente de 60 anos, em 3º dia de re-internação em UTI por quadro de:")

    def test_o_motor_numera_os_problemas(self):
        self.assertEqual(F.abertura(com(problemas=["1. Sepse", "  => foco urinário", "=> E. coli", "4. HAS"]))[1:],
                         ["1. Sepse", "   => foco urinário", "   => E. coli", "2. HAS"])

    def test_idade_ilegivel_vira_interrogacao_e_aviso(self):
        for escrito in ("?M", "6?M", "", None):
            with self.subTest(escrito=escrito):
                leito = com(idade_sexo=escrito)
                self.assertTrue(F.abertura(leito)[0].startswith("Paciente de ? anos, em 3º dia"), F.abertura(leito))
                avisos = motor.compute_leito(leito, META)["avisos"]
                self.assertTrue(any(a.startswith("idade ilegível") for a in avisos), avisos)

    def test_idade_sem_o_sexo_e_lida(self):
        self.assertTrue(F.abertura(com(idade_sexo="60 anos"))[0].startswith("Paciente de 60 anos,"))

    def test_o_dia_de_uti_em_cada_forma(self):
        for escrito, dia in (("D12 UTI", "12"), ("D10 DH / D3 UTI", "3"), ("4º dia UTI (DH 10)", "4"), ("D? UTI", "?"),
                             ("4º", "4"), ("4º dia", "4"), ("4º dia de internação em UTI", "4"),
                             # o primeiro ordinal é o dia hospitalar
                             ("10º DH, 3º dia UTI", "3"), ("10º dia de internação, 3º dia UTI", "3"),
                             ("10º DH | D3", "?"), ("10º DH na UTI", "?"), ("10º dia hospitalar", "?"),
                             ("10º DIH na UTI", "?"), ("5º PO na UTI", "?"), ("5º POi na UTI", "?"),
                             ("5º DPO na UTI", "?"), ("5º P.O. na UTI", "?"), ("5º D.P.O. na UTI", "?"),
                             ("5º pós-operatório na UTI", "?"), ("5º dia de pós operatório na UTI", "?"),
                             ("5º PÓS-OP na UTI", "?"), ("10º D.I.H. na UTI", "?"), ("10º D.H. na UTI", "?"),
                             ("10º DIH, 3º dia UTI", "3"), ("5º DPO, 3º dia UTI", "3"),
                             ("10º D.I.H. / 3º dia de UTI", "3"),
                             ("?3º dia UTI", "?")):
            with self.subTest(escrito=escrito):
                leito = com(dia_uti=escrito)
                self.assertIn(f", em {dia}º dia de internação em UTI", F.abertura(leito)[0])
                avisos = motor.compute_leito(leito, META)["avisos"]
                self.assertEqual(any(a.startswith("dia de UTI") for a in avisos), dia == "?", avisos)


class Antecedentes(unittest.TestCase):
    def test_peso_e_altura_cada_um_por_si(self):
        for medidas, linha in (({"peso_kg": 72.5}, ["Peso: 72,5 kg"]), ({"altura_cm": 165}, ["Altura: 165 cm"]),
                               ({"peso_kg": "?", "altura_cm": 165}, ["Altura: 165 cm"]), ({}, [])):
            with self.subTest(medidas=medidas):
                self.assertEqual(F.antecedentes(medidas), linha)

    def test_a_ordem_com_o_que_ha(self):
        self.assertEqual(F.antecedentes({"muc": ["MUC: nega."], "historia": ["HPMA: queda."], "peso_kg": 80,
                                         "antecedentes": [], "alergia": "nega"}),
                         ["HPMA: queda.", "Peso: 80 kg", "MUC: nega.", "Alergias: Nega"])

    def test_texto_com_quebra_de_linha_e_subitem(self):
        leito = {"historia": ["HMA: febre."], "antecedentes": ["AP: HAS."], "muc": ["MUC: AAS."], "alergia": "nega",
                 "peso_kg": 70}
        linhas = {"historia": "HMA: febre.", "antecedentes": "AP: HAS.", "peso_kg": "Peso: 70 kg", "muc": "MUC: AAS.",
                  "alergia": "Alergias: Nega"}
        for ordem, sai in ((None, ["historia", "antecedentes", "peso_kg", "muc", "alergia"]),
                           (["alergia", "antecedentes", "muc", "peso_kg", "historia"],) * 2,
                           # o bloco que a fonte não tinha entra depois do que o antecede na ordem do BRIEFING
                           (["antecedentes", "historia", "alergia"],
                            ["antecedentes", "peso_kg", "muc", "historia", "alergia"]),
                           (["muc", "antecedentes"], ["historia", "muc", "alergia", "antecedentes", "peso_kg"])):
            with self.subTest(ordem=ordem):
                self.assertEqual(F.antecedentes({**leito, "ordem_antecedentes": ordem}), [linhas[c] for c in sai])
        self.assertEqual(F.antecedentes({"historia": "HMA: queda.\n\n=> TC sem fratura"}),
                         ["HMA: queda.", "   => TC sem fratura"])


class LinhasDaFonte(unittest.TestCase):
    """`linhas_da_fonte`: a linha da evolução anterior sai como está enquanto disser o mesmo que os campos."""
    PESO = {"linha": "Peso aprox.: 70kg // Altura: 1,72 m", "campos": {"peso_kg": 70, "altura_cm": 172}}
    ALERGIA = {"linha": "ALERGIAS: Nega.", "campos": {"alergia": "Nega."}}
    USO = {"linha": "Sedação: Não || NPT: Não || TNE: Sim", "campos": {"sedacao": [], "npt": False, "tne": True}}

    def test_o_valor_e_o_mesmo(self):
        self.assertEqual(F.antecedentes({"peso_kg": 70, "altura_cm": 172, "alergia": "Nega.", "muc": ["MUC: AAS."],
                                         "linhas_da_fonte": [self.ALERGIA, self.PESO]}),
                         ["Peso aprox.: 70kg // Altura: 1,72 m", "MUC: AAS.", "ALERGIAS: Nega."])
        self.assertEqual(F.uso({"uso": {"dva": [], "sedacao": [], "antibioticos": [], "npt": False, "tne": True},
                                "linhas_da_fonte": [self.USO]}, DATA),
                         ["Drogas Vasoativas: Não.", "Sedação: Não || NPT: Não || TNE: Sim", "Antibióticos: Não."])

    def test_o_valor_mudou(self):
        self.assertEqual(F.antecedentes({"peso_kg": 71, "altura_cm": 172, "alergia": "Dipirona",
                                         "linhas_da_fonte": [self.ALERGIA, self.PESO]}),
                         ["Peso: 71 kg | Altura: 172 cm", "Alergias: Dipirona"])
        self.assertEqual(F.uso({"uso": {"sedacao": ["Fentanil"], "npt": False, "tne": True},
                                "linhas_da_fonte": [self.USO]}, DATA),
                         ["Sedação: Fentanil", "NPT: Não.", "TNE: Sim."])

    def test_antibiotico_em_uso_na_linha_da_fonte_ganha_o_d_do_plantao(self):
        atb = [{"nome": "Tazocin", "inicio": "30/12/25"}]
        for escrita, sai in (("(D1, I: 30/12/25 - Atual)", "(D2, I: 30/12/25 - Atual)"),
                             ("(D?, DI: 30/12/25 - Atual)", "(D2, DI: 30/12/25 - Atual)"),
                             ("( D1, I: 30/12/25 - Atual )", "( D2, I: 30/12/25 - Atual )"),
                             ("(DI: 30/12/25 - Atual)", "(DI: 30/12/25 - Atual)")):
            linha = "Sedação: Não || Antibióticos: Sim - Tazocin %s || NPT: Não"
            fonte = {"linha": linha % escrita, "campos": {"sedacao": [], "antibioticos": atb, "npt": False}}
            leito = {"uso": {"sedacao": [], "antibioticos": atb, "npt": False}, "linhas_da_fonte": [fonte]}
            with self.subTest(escrita):
                self.assertEqual(F.uso(leito, DATA), [linha % sai])
        leito["uso"]["antibioticos"] = atb + [{"nome": "Azitromicina", "inicio": "31/12/25"}]
        self.assertEqual(F.uso(leito, DATA), [
            "Sedação: Não.", "Antibióticos: Sim - Tazocin (D2, I: 30/12/25 - Atual) + Azitromicina (D1, I: 31/12/25 - "
            "Atual)", "NPT: Não."])

    def test_a_altura_que_a_linha_nao_tinha_volta_para_a_forma_do_motor(self):
        so_peso = {"linha": "Peso aprox.: 65kg.", "campos": {"peso_kg": 65}}
        self.assertEqual(F.antecedentes({"peso_kg": 65, "linhas_da_fonte": [so_peso]}), ["Peso aprox.: 65kg."])
        self.assertEqual(F.antecedentes({"peso_kg": 65, "altura_cm": 170, "linhas_da_fonte": [so_peso]}),
                         ["Peso: 65 kg | Altura: 170 cm"])

    def test_frase_da_abertura_com_o_conector_da_fonte(self):
        self.assertEqual(F.abertura(com(internacao="internação UTI devido quadro de"))[0],
                         "Paciente de 60 anos, em 3º dia de internação UTI devido quadro de:")

    def test_sem_tipografia(self):  # o que a comparação de linhas não conta como diferença
        for a, b in (("IOT - Não", "IOT - Não ."), ("1. \tHAS ", "1. HAS"), ("SNE -  Não.", "SNE - Não.")):
            with self.subTest(a):
                self.assertEqual(F.sem_tipografia(a), F.sem_tipografia(b))
        self.assertNotEqual(F.sem_tipografia("ALERGIAS: Nega"), F.sem_tipografia("Alergias: Nega"))


class Dispositivos(unittest.TestCase):
    FORMAS = [({"nome": "IOT"}, "IOT - Não."),
              ({"nome": "SVD", "inicio": "30/12/25"}, "SVD - Sim (30/12/25)"),
              ({"nome": "CVC", "sitio": "VJID", "inicio": "01/01/2026"}, "CVC - Sim (VJID - 01/01/26)"),
              ({"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"}, "SVD - Não (28/12 a 30/12/25)"),
              ({"nome": "CVC", "sitio": "VJID", "inicio": "28/12/25", "fim": "30/12/25"},
               "CVC - Não (VJID - 28/12 a 30/12/25)"),
              ({"nome": "CVC", "inicio": "28/12/25", "fim": "01/01/26"}, "CVC - Não (28/12/25 a 01/01/26)"),
              ({"nome": "SNE", "inicio": "30/12/25", "troca": {"nome": "SNG", "data": "01/01/26"}},
               "SNE - Sim (30/12/25) => SNG (01/01/26)"),
              ({"nome": "IOT", "inicio": "20/12", "fim": "31/12/25", "troca": {"nome": "TQT", "data": "31/12/25"}},
               "IOT - Não (20/12 a 31/12/25) => TQT (31/12/25)"),
              ({"nome": "CVC", "sitio": "VJID", "inicio": "?"}, "CVC - Sim (VJID - ?)"),
              ("Outros - AVP em MSE (20G)", "Outros - AVP em MSE (20G)")]

    def test_cada_forma(self):
        for item, linha in self.FORMAS:
            with self.subTest(linha):
                self.assertEqual(F.dispositivos({"dispositivos": [item]}), [linha])

    def test_texto_do_contrato_antigo_fica_de_fora(self):
        self.assertEqual(F.dispositivos({"dispositivos": "CVC VJID 01/01  ·  SVD 30/12"}), [])
        self.assertEqual(F.dispositivos({}), [])

    def test_sitio_sem_data_e_retirado_sem_inicio_avisam(self):
        leito = com(dispositivos=[{"nome": "CVC", "sitio": "VJID"}, {"nome": "SVD", "fim": "30/12/25"}])
        self.assertEqual(F.dispositivos(leito), ["CVC - Não.", "SVD - Não (? a 30/12/25)"])
        avisos = motor.compute_leito(leito, META)["avisos"]
        self.assertTrue(any(a.startswith("CVC") and "sem data de início" in a for a in avisos), avisos)
        self.assertTrue(any(a.startswith("SVD") and "sem data de início" in a for a in avisos), avisos)

    def test_linha_da_ficha_so_com_os_presentes(self):
        self.assertEqual(F.disp_da_ficha(LEITO), "CVC VJID 01/01  ·  Cateter arterial radial E 01/01  ·  SVD 30/12  ·  "
                                                 "SNE 30/12")

    def test_linha_da_ficha_com_troca_retirado_e_linha_livre(self):
        itens = [i for i, _ in self.FORMAS[3:4] + self.FORMAS[6:8] + self.FORMAS[9:]]
        self.assertEqual(F.disp_da_ficha({"dispositivos": itens + ["PICC - Não."]}),
                         "SNG 01/01  ·  TQT 31/12  ·  Outros - AVP em MSE (20G)")

    def test_retirado_em_texto_fica_fora_da_ficha_com_qualquer_traco(self):
        for linha in ("SVD - Não (VJID - 04/04/25-05/05/25)", "SVD – Não (VJID - 04/04/25 a 05/05/25)",
                      "IOT — Não (04/04/25 a ?)", "IOT – Nao (04/04 - 05/05/25)"):
            with self.subTest(linha):
                self.assertEqual(F.disp_da_ficha({"dispositivos": [linha, "Outros – AVP em MSE (20G)"]}),
                                 "Outros – AVP em MSE (20G)")

    def test_troca_escrita_em_texto_da_o_dispositivo_novo(self):
        for linha, novo in (("SNE - Não (04/04/25-05/05/25) => SNG (06/05/25)", "SNG 06/05"),
                            ("CVC – Não (04/04 - 05/05/25) => PICC (MSE - 06/05/25).", "PICC MSE 06/05"),
                            ("SVD - Não (04/04/25-05/05/25) => SVD (?)", "SVD ?"),
                            ("IOT - Não (04/04 a 05/05/25) => nova IOT (05/05 a 06/06/25)", ""),
                            ("CVC - Não (04/04-05/05/25) => PICC (MSE - 06/05/25 - 07/06/25)", ""),
                            ("CVC - Não (04/04-05/05/25) => PICC (06/05/25 - 07/06/25)", "")):
            with self.subTest(linha):
                self.assertEqual(F.disp_da_ficha({"dispositivos": [linha]}), novo)

    def test_linha_da_ficha_com_o_texto_antigo(self):
        self.assertEqual(F.disp_da_ficha({"dispositivos": "CVC VJID 01/01  ·  SVD 30/12"}), "CVC VJID 01/01  ·  SVD 30/12")
        self.assertEqual(F.disp_da_ficha({}), "")


class Uso(unittest.TestCase):
    def test_nada_em_uso(self):
        self.assertEqual(uso(dva=[], sedacao=[], antibioticos=[], npt=False, tne=False),
                         ["Drogas Vasoativas: Não.", "Sedação: Não.", "Antibióticos: Não.", "NPT: Não.", "TNE: Não."])

    def test_mais_de_uma_droga(self):
        self.assertEqual(uso(dva=["Noradrenalina", "Vasopressina"], sedacao=["Fentanil", "Midazolam"], npt=True),
                         ["Drogas Vasoativas: Noradrenalina + Vasopressina", "Sedação: Fentanil + Midazolam",
                          "NPT: Sim."])  # item que o JSON não traz fica de fora: o motor não escreve "Não." por conta

    def test_antibioticos_com_inicios_diferentes(self):
        self.assertEqual(uso(antibioticos=[{"nome": "Meropenem", "inicio": "01/01/26"},
                                           {"nome": "Tazocin", "inicio": "30/12"},
                                           {"nome": "Vancomicina", "inicio": "01/01/2026"}]),
                         ["Antibióticos: Sim - Meropenem + Vancomicina (D0, I: 01/01/26 - Atual) + "
                          "Tazocin (D2, I: 30/12/25 - Atual)"])

    def test_previos(self):
        self.assertEqual(uso(antibioticos=[], antibioticos_previos=[
            {"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"},
            {"nome": "Cefazolina", "inicio": "27/12/25", "fim": "27/12/25"}]),
            ["Antibióticos: Não.", "   => Prévios: Ceftriaxona (28/12/25 a 30/12/25) // Cefazolina (27/12/25 Apenas)"])

    def test_hemocomponentes_na_ultima_linha(self):
        self.assertEqual(uso(tne=True, hemocomponentes=[{"item": "02CH", "data": "31/12/25"},
                                                        {"item": "01 PFC", "data": "01/01/26"}]),
                         ["TNE: Sim.", "Hemocomponentes: 02CH (31/12/25) + 01 PFC (01/01/26)"])

    def test_inicio_ilegivel_ou_depois_do_plantao_nao_tem_d(self):
        for inicio in ("?", "05/01/26"):
            with self.subTest(inicio=inicio):
                leito = com(uso={"antibioticos": [{"nome": "Tazocin", "inicio": inicio}]})
                self.assertEqual(F.uso(leito, DATA), [f"Antibióticos: Sim - Tazocin (D?, I: {inicio} - Atual)"])
                avisos = motor.compute_leito(leito, META)["avisos"]
                self.assertTrue(any("Tazocin" in a and "início" in a for a in avisos), avisos)

    def test_inicio_sem_ano_ha_mais_de_60_dias_nao_tem_d(self):  # 20/10 num plantão de 19/10 daria D364, com o ano 25
        for data, inicio, sai in (("19/10/2026", "20/10", "D?, I: 20/10"), ("01/03/2026", "31/12", "D60, I: 31/12/25"),
                                  ("02/03/2026", "31/12", "D?, I: 31/12"), ("19/10/2026", "20/10/25", "D364, I: 20/10/25")):
            with self.subTest(data=data, inicio=inicio):
                leito = com(uso={"antibioticos": [{"nome": "Tazocin", "inicio": inicio}]})
                self.assertEqual(F.uso(leito, data), [f"Antibióticos: Sim - Tazocin ({sai} - Atual)"])
                avisos = motor.compute_leito(leito, dict(META, data=data))["avisos"]
                self.assertEqual(any("ATB Tazocin" in a and "início" in a for a in avisos), "D60" not in sai, avisos)

    def test_curso_longo_avisa(self):
        leito = com(uso={"antibioticos": [{"nome": "Tazocin", "inicio": "01/10/25"}]})
        self.assertEqual(F.uso(leito, DATA), ["Antibióticos: Sim - Tazocin (D92, I: 01/10/25 - Atual)"])
        self.assertTrue(any("há 92 dias" in a for a in motor.compute_leito(leito, META)["avisos"]))


class ExamesComplementares(unittest.TestCase):
    def test_subitem_e_titulo_de_grupo(self):
        self.assertEqual(F.exames_complementares({"exames_complementares": [
            "Exames Externos:", "- TC de crânio (28/12/25): sem sangramento.", "=> Demais achados: atrofia.", ""]}),
            ["Exames Externos:", "- TC de crânio (28/12/25): sem sangramento.", "   => Demais achados: atrofia."])


if __name__ == "__main__":
    unittest.main()
