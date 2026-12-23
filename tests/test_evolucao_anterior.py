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


class MesmoPaciente(unittest.TestCase):
    """O leito troca de dono: só se copia da evolução anterior com o paciente conferido pelo nome."""

    def confere(self, situacao, anterior, hoje, confirmado=None):
        registro = {"nome": anterior, "exame_fisico": ["Neurológico: RASS 0."]}
        dados, achada = EA.do_paciente(registro, hoje, confirmado)
        self.assertEqual(achada, situacao)
        self.assertEqual(dados.get("exame_fisico"), ["Neurológico: RASS 0."] if situacao == "mesmo" else None)
        if situacao != "mesmo":
            self.assertEqual(dados, {})

    def test_mesmo_paciente(self):
        for a, b in (("MARIA SILVA", "MARIA SILVA"), ("MARIA", "Maria"),
                     ("JOÃO S. PEREIRA", "Joao Silva Pereira"), ("ANTONIO DOS SANTOS LIMA", "ANTONIO SANTOS LIMA"),
                     ("MARIA J. SILVA", "MARIA SILVA"), ("JOSE SOUZA E LIMA", "JOSE SOUZA LIMA"),
                     ("MARIA SILVA", "MARIA JOSE SILVA")):  # limite: só pelo nome não há como distinguir
            with self.subTest(f"{a} x {b}"):
                self.confere("mesmo", a, b)
                self.confere("mesmo", b, a)

    def test_nome_que_coincide_so_em_parte_fica_em_duvida(self):
        for a, b in (("MARIA APARECIDA DA SILVA", "MARIA JOSE DA SILVA"), ("JOSE SILVA", "PEDRO SILVA"),
                     ("MARIA J. SILVA", "MARIA APARECIDA SILVA"), ("MARIA", "MARIA SILVA"),
                     ("MARIA S. SILVA", "MARIA APARECIDA SILVA"),  # o S. não é o Silva que já casou
                     ("MARIA E. SILVA", "MARIA APARECIDA SILVA"), ("MARIA J. SILVA", "MARIA A. SILVA"),
                     ("JOSE SA", "JOSE LI"), ("MARIA SA SILVA", "MARIA LI SILVA"),
                     ("MARIA JOSE SILVA", "JOSE MARIA SILVA")):
            with self.subTest(f"{a} x {b}"):
                self.confere("duvida", a, b)
                self.confere("duvida", b, a)

    def test_outro_paciente_e_sem_nome(self):
        self.confere("outro", "JOSE PEREIRA", "MARIA INVENTADA")
        self.confere("outro", "ANTONIO DOS SANTOS", "MARIA DOS ANJOS")  # conectivo não casa
        for a, b in (("", "MARIA SILVA"), ("MARIA SILVA", ""), ("MARIA SILVA", None), ("X", "MARIA SILVA")):
            with self.subTest(f"{a} x {b}"):
                self.confere("sem_nome", a, b)

    def test_confirmacao_explicita(self):
        self.confere("mesmo", "JOSE SILVA", "PEDRO SILVA", True)
        self.confere("mesmo", "", "MARIA SILVA", True)
        self.confere("outro", "JOSE PEREIRA", "MARIA INVENTADA", True)
        for a, b in (("MARIA SILVA", "MARIA SILVA"), ("JOSE SILVA", "PEDRO SILVA"), ("", "MARIA SILVA")):
            with self.subTest(f"{a} x {b}"):
                self.confere("outro", a, b, False)  # homônimo


if __name__ == "__main__":
    unittest.main()
