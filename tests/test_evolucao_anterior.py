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


if __name__ == "__main__":
    unittest.main()
