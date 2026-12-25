# -*- coding: utf-8 -*-
"""A evolução inteira do exemplo: igual ao texto de referência e, linha a linha, na forma do docs/BRIEFING.md.
Regravar o texto de referência depois de uma mudança de formato:
    ATUALIZAR_GOLDEN=1 python3 -m unittest tests/test_evolucao_completa.py
Rodar: python3 -m unittest discover -s tests"""
import json
import os
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import gramatica  # noqa: E402
import motor  # noqa: E402
from gramatica import fora_da_forma  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
GOLDEN = RAIZ / "tests" / "golden" / "evolucao-exemplo.txt"

class EvolucaoCompleta(unittest.TestCase):
    maxDiff = None

    def test_exemplo_igual_ao_texto_de_referencia(self):
        texto, _ = motor.build(EXEMPLO)
        if os.environ.get("ATUALIZAR_GOLDEN") == "1":
            GOLDEN.write_text(texto, encoding="utf-8")
        self.assertEqual(texto, GOLDEN.read_text(encoding="utf-8"))

    def test_cada_linha_na_forma_da_secao_e_na_ordem(self):
        self.assertEqual(fora_da_forma(GOLDEN.read_text(encoding="utf-8")), [])

    def test_a_forma_acusa_o_que_ele_corrigiu(self):
        """As correções dele de 20/12 e 24/12, uma a uma, sobre o texto de referência."""
        certo = GOLDEN.read_text(encoding="utf-8")
        casos = {
            "cabeçalho antigo": ("99 - PACIENTE", "LEITO 99  PACIENTE"),
            "peso nos sinais vitais": ("Dieta: enteral", "Peso: 70 kg | Altura: 172 cm\nDieta: enteral"),
            "comentário na sedação": ("Sedação: Não.", "Sedação: Não. (paciente acordado)"),
            "dose do antibiótico no Uso": ("Sim - Tazocin +", "Sim - Tazocin 4,5 g EV 6/6 h (D2) +"),
            "bomba antes do BH": ("BH: + 400 ml\nInfusões:\n", "Infusões:\nBH: + 400 ml\n"),
            "diluição na bomba": ("-- Noradrenalina: 0", "-- Noradrenalina: 16 mg/250 ml, 0"),
            "eletrólitos na linha de UR e CR": ("mg/dl\nNA: 138", "mg/dl | NA: 138"),
            "gasometria sem o tipo": ("Gaso arterial (", "Gaso ("),
            "rótulo do exame físico": ("- Sistema Digestório:", "- TGI:"),
            "Profilaxias antes do fim": ("cabeceira 30º.", "cabeceira 30º.\n5. Social: visita."),
            "seção fora": ("\nExames Complementares:\n- RX de tórax (30/12/25): consolidação em base direita.\n", ""),
        }
        for caso, (de, para) in casos.items():
            with self.subTest(caso):
                self.assertIn(de, certo)
                self.assertNotEqual(fora_da_forma(certo.replace(de, para)), [])

    def test_cada_linha_do_dia_recusada_com_o_motivo(self):
        fisico = GOLDEN.read_text(encoding="utf-8").split("Exame físico:\n")[1].split("\n\n")[0].splitlines()
        self.assertEqual(gramatica.recusadas("exame físico", ["Exame físico: "] + fisico), [])
        for linhas, esperado in ((["Exame Físico Geral:"] + fisico, [(0, "título")]),
                                 (["Exame físico:", "- SNC: ECG 15.", *fisico], [(1, "forma")]),
                                 (["Exame físico:", *fisico[1:], fisico[0]], [(6, "ordem")]),
                                 (["Exame físico:", *fisico, fisico[-1]], [(7, "ordem")]),
                                 (["Exame físico:", fisico[-1]], [])):  # linha que falta não é linha recusada
            with self.subTest(linhas[:2]):
                self.assertEqual(gramatica.recusadas("exame físico", linhas), esperado)
        self.assertEqual(gramatica.recusadas("impressão", ["Impressão / Problemas ativos:", "=> <texto>"]), [])

    def test_secao_que_o_titulo_abre(self):
        for linha, secao in (("Exame Físico Geral:", "exame físico"), ("Sinais vitais 00 - 05 h + balanço 00 - 07 h:",
                             "sinais vitais e balanço"), ("Balanço 24 h:", "sinais vitais e balanço"),
                             ("Uso: ", "uso"), ("Impressão / Problemas ativos: ", "impressão"),
                             ("Exames Externos:", None), ("BH: + 400 ml", None), ("- Laboratório de rotina", None)):
            with self.subTest(linha):
                self.assertEqual(gramatica.secao(linha), secao)


if __name__ == "__main__":
    unittest.main()
