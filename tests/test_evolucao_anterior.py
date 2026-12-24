# -*- coding: utf-8 -*-
"""Leitor da evolução anterior. Rodar: python3 -m unittest discover -s tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import evolucao_anterior as EA  # noqa: E402
import gerar_docx  # noqa: E402
import motor  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))


class LerEvolucao(unittest.TestCase):
    def test_le_o_word_que_o_proprio_gerador_faz(self):
        with tempfile.TemporaryDirectory() as tmp:
            evo = Path(tmp) / "evo.docx"
            gerar_docx.gerar_evolucoes(EXEMPLO, evo)
            leitos, avisos = EA.ler(EA.linhas_do_arquivo(evo))
        l = EXEMPLO["leitos"][0]
        # o Word sai com o texto limpo pelo motor (05/12/2026); o leitor devolve esse texto
        secoes = dict(motor.compute_leito(l, EXEMPLO["meta"])["secoes"])
        self.assertEqual(avisos, [])
        self.assertEqual(leitos["99"]["exame_fisico"], secoes["Exame físico:"])
        self.assertEqual(leitos["99"]["plano_anterior"], secoes["Plano terapêutico e Condutas:"])
        self.assertEqual(leitos["99"]["laboratorio_anterior"],  # sem a linha CLCR do motor
                         [x for x in secoes["Laboratório:"] if not x.startswith("CLCR")])
        for campo in ("peso_kg", "altura_cm"):  # o peso e a altura passam de um dia para o outro
            self.assertEqual(leitos["99"].get(campo), l.get(campo), campo)
        self.assertEqual(leitos["99"]["nome"], "PACIENTE FICTÍCIO DE EXEMPLO")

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


class Prontuario(unittest.TestCase):
    """A parte da evolução que passa de um dia para o outro (a evolução completa de 23/12/2026), no formato do Word
    dele de 20/12/2026: "02 - NOME", "Paciente de … por quadro de:", antecedentes, dispositivos, uso e exames."""

    TEXTO = """02 - NOME COMPLETO
EVOLUÇÃO NOTURNA UTI 2 09/01/26

Paciente de 60 anos, em 02° dia de internação em UTI por quadro de:

1. Pneumonia comunitária
2. Sepse
   => CURB-65 2

HAP: Paciente proveniente de outro hospital.
AP: HAS; DLP.
Peso: 70 kg | Altura: 170 cm
Alergias: Nega

Dispositivos:
IOT - Não.
CVC - Sim (VJID - 08/01/26)

Uso:
Drogas Vasoativas: Não.
Antibióticos: Sim - Tazocin (DI: 09/01/26 - Atual)

Exames Complementares:
- EcoTT (09/01/26): FEVE 55%.
Exames Externos:
- TC de tórax (08/01/26): Sem derrame.

Sinais vitais + balanço 24 h:
PAS: 130 - 100 mmHg

Exame físico:
- SNC: ECG 15.

Plano terapêutico e Condutas:
1. Pneumonia: mantido Tazocin.
""".splitlines()

    def test_cada_parte_com_o_texto_dele(self):
        leitos, _ = EA.ler(self.TEXTO)
        self.assertEqual(leitos["02"]["prontuario"], {
            "abertura": "Paciente de 60 anos, em 02° dia de internação em UTI por quadro de:",
            "diagnosticos": ["1. Pneumonia comunitária", "2. Sepse", "   => CURB-65 2"],
            "antecedentes": ["HAP: Paciente proveniente de outro hospital.", "AP: HAS; DLP.",
                             "Peso: 70 kg | Altura: 170 cm", "Alergias: Nega"],
            "dispositivos": ["IOT - Não.", "CVC - Sim (VJID - 08/01/26)"],
            "uso": ["Drogas Vasoativas: Não.", "Antibióticos: Sim - Tazocin (DI: 09/01/26 - Atual)"],
            "exames": ["- EcoTT (09/01/26): FEVE 55%.", "Exames Externos:", "- TC de tórax (08/01/26): Sem derrame."],
        })

    def test_o_que_ja_se_lia_continua_igual(self):
        l = EA.ler(self.TEXTO)[0]["02"]
        self.assertEqual((l["nome"], l["exame_fisico"], l["plano_anterior"], l["peso_kg"], l["altura_cm"]),
                         ("NOME COMPLETO", ["- SNC: ECG 15."], ["1. Pneumonia: mantido Tazocin."], 70, 170))

    def test_exames_escritos_depois_do_exame_fisico(self):  # nota de admissão: os exames vêm no fim
        texto = ["03 - NOME", "Paciente de 40 anos, em 1º dia de internação por quadro de:", "1. Pneumonia", "Exame Físico Geral:",
                 "- Geral: bom.", "Exames Complementares:", "- ECG (10/01/26): sinusal.", "Impressão Clínica:", "1. Pneumonia."]
        l = EA.ler(texto)[0]["03"]
        self.assertEqual((l["exame_fisico"], l["prontuario"]["exames"]), (["- Geral: bom."], ["- ECG (10/01/26): sinusal."]))

    @staticmethod
    def prontuario(*linhas, leito="02 - NOME COMPLETO"):
        return EA.ler([leito, *linhas, "Exame físico:", "- SNC: ECG 15."])[0]["02"].get("prontuario")

    def test_abertura_escrita_de_outro_jeito_nao_perde_o_que_vem_depois(self):
        for abertura in ("Paciente de 60 anos, em 2º dia de UTI por quadro de", "Paciente de 60 anos, em D2 de UTI por:",
                         "Paciente masculino, 60 anos, em 2º dia de UTI por quadro de:",
                         "Paciente de 60 anos, internado por quadro de: Pneumonia"):
            with self.subTest(abertura):
                p = self.prontuario("EVOLUÇÃO NOTURNA UTI 2 09/01/26", abertura, "1. Sepse", "Alergias: dipirona",
                                    "Dispositivos:", "CVC - Não")
                self.assertEqual((p["abertura"], p["diagnosticos"], p["antecedentes"], p["dispositivos"]),
                                 (abertura, ["1. Sepse"], ["Alergias: dipirona"], ["CVC - Não"]))

    def test_sem_abertura_o_texto_fica_nos_antecedentes(self):
        p = self.prontuario("HPMA: tosse.", "Alergias: dipirona", "Uso:", "NPT: Não.")
        self.assertEqual((p["abertura"], p["antecedentes"]), ("", ["HPMA: tosse.", "Alergias: dipirona"]))

    def test_diagnostico_sem_numero(self):
        p = self.prontuario("Paciente de 60 anos, em 2º dia de UTI por quadro de:", "- Pneumonia", "Sepse", "", "AP: HAS")
        self.assertEqual((p["diagnosticos"], p["antecedentes"]), (["- Pneumonia", "Sepse"], ["AP: HAS"]))

    def test_subtitulo_dentro_da_historia_e_dos_exames_e_texto(self):
        p = self.prontuario("Paciente de 60 anos, em 2º dia de UTI por quadro de:", "1. Sepse", "HPMA: tosse.",
                            "Evolução na UTI:", "- intubado", "Sinais vitais na admissão:", "PA 120 x 80",
                            "Paciente de alta da enfermaria, no dia seguinte:", "Alergias: dipirona",
                            "Exames Complementares:", "Laboratório (09/01/26):", "- Hb 9", "- TC normal", "---")
        self.assertEqual(p["abertura"], "Paciente de 60 anos, em 2º dia de UTI por quadro de:")
        self.assertEqual(p["antecedentes"], [
            "HPMA: tosse.", "Evolução na UTI:", "- intubado", "Sinais vitais na admissão:", "PA 120 x 80",
            "Paciente de alta da enfermaria, no dia seguinte:", "Alergias: dipirona"])
        self.assertEqual(p["exames"], ["Laboratório (09/01/26):", "- Hb 9", "- TC normal"])

    def test_titulo_com_o_texto_na_mesma_linha_e_exames_externos_primeiro(self):
        p = self.prontuario("Dispositivos: CVC - Não", "SVD - Não", "Uso: NPT: Não", "Exames Externos:", "- TC normal")
        self.assertEqual((p["dispositivos"], p["uso"], p["exames"]),
                         (["CVC - Não", "SVD - Não"], ["NPT: Não"], ["Exames Externos:", "- TC normal"]))

    def test_leito_com_letra_e_diagnostico_com_traco(self):
        leitos, _ = EA.ler(["05A - NOME", "Paciente de 60 anos, em 2º dia de UTI por quadro de:", "10 - Infecção",
                            "Exame físico:", "- SNC: ECG 15."])
        self.assertEqual(list(leitos), ["05A"])
        self.assertEqual(leitos["05A"]["prontuario"]["diagnosticos"], ["10 - Infecção"])

    def test_evolucao_so_com_as_secoes_do_dia_nao_tem_prontuario(self):
        self.assertIsNone(self.prontuario("60M  ·  D3 UTI  ·  Evolução diurna UTI 2  ·  10/01/2026", "",
                                          "Sinais vitais + balanço 24 h:", "PAS: 130 - 100 mmHg", leito="LEITO 02  NOME"))


if __name__ == "__main__":
    unittest.main()
