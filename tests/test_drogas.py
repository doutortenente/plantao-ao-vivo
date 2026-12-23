# -*- coding: utf-8 -*-
"""Testes da lista de drogas (drogas.py). Rodar: python3 -m unittest discover -s tests"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parents[1] / "skills" / "sasi-ingest-export" / "scripts" / "drogas.py"
ABRE = "LISTA = (\n"


def rodar(arquivo):
    return subprocess.run([sys.executable, "-B", str(arquivo)], capture_output=True, text=True, encoding="utf-8")


class ListaMalEscritaNaoCarrega(unittest.TestCase):
    def carregar_com(self, linha):
        """Carrega uma cópia da lista de verdade com mais uma linha."""
        texto = ARQUIVO.read_text(encoding="utf-8")
        self.assertEqual(texto.count(ABRE), 1)
        with tempfile.TemporaryDirectory() as pasta:
            copia = Path(pasta) / "drogas.py"
            copia.write_text(texto.replace(ABRE, ABRE + linha + "\n"), encoding="utf-8")
            return rodar(copia)

    def test_linha_certa_carrega(self):
        r = self.carregar_com('("xptozol", Droga("xptozol", ("marcax",), "bula do Marcax")),')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_o_erro_cita_o_nome(self):
        for linha, nome in (
                ('("xptozol", Droga("xptozol", ("plasil",), "bula")),', "plasil"),  # outro nome de outra droga
                ('("xptozol", Droga("xptozol", ("dipirona",), "bula")),', "dipirona"),  # genérico de outra
                ('("dipirona", Droga("dipirona", (), "bula")),', "dipirona"),  # a mesma droga em duas linhas
                ('("xptozol", Droga("xptozol", ("fenta",), "bula")),', "fenta"),  # abreviação de bomba
                ('("xptozol", Droga("xptozol", (), "")),', "xptozol"),
                ('("xptozol", Droga("xptozol", (), "  ")),', "xptozol"),
                ('("xptozol", Droga("xptozol", ("márcax",), "bula")),', "márcax"),
                ('("xptozol", Droga("xptozol", ("Marcax",), "bula")),', "Marcax"),
                ('("xptozol", Droga("xptozol", ("",), "bula")),', "xptozol"),
                ('("xptozol", Droga("xptozol", ("marcax"), "bula")),', "xptozol")):  # faltou a vírgula da tupla
            with self.subTest(linha):
                r = self.carregar_com(linha)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f'"{nome}"', r.stderr.strip().splitlines()[-1])


class ImprimirALista(unittest.TestCase):
    def test_uma_linha_por_droga_com_a_fonte(self):
        r = rodar(ARQUIVO)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        linhas = r.stdout.splitlines()
        self.assertEqual(linhas[0], "droga | outros nomes | grupo de alergia | pode repetir | fonte")
        # 64 das checagens, 13 de bomba, 3 de proteção gástrica e 2 antieméticos na estreia; a lista só cresce
        self.assertGreaterEqual(len(linhas), 1 + 82)
        for linha in linhas:
            colunas = linha.split(" | ")
            self.assertTrue(len(colunas) == 5 and all(c.strip() for c in colunas), linha)
        for esperada in ("metoclopramida | plasil | metoclopramida | sim | bulas do Plasil: Sanofi e bulas.med.br",
                         "fentanil | fentanila, fentanest, fenta (só bomba) | opioide | não | "
                         "lista das checagens, sem bula anotada",
                         "oxacilina | - | penicilina | não | lista das checagens, sem bula anotada"):
            self.assertIn(esperada, linhas)


if __name__ == "__main__":
    unittest.main()
