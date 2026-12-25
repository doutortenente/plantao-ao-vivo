# -*- coding: utf-8 -*-
"""O roteiro da skill plantao diz para onde vai cada campo que o leitor da evolução anterior devolve.

A tabela do passo "Blocos fixos" é conferida contra o leitor (as chaves que ele devolve) e contra o contrato (as
chaves que o leito aceita). Rodar: python3 -m unittest discover -s tests -p test_skill_plantao.py
"""
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import contrato  # noqa: E402
import evolucao_anterior  # noqa: E402

SKILL = (RAIZ / "skills" / "plantao" / "SKILL.md").read_text(encoding="utf-8")
MESMA_CHAVE = "a mesma chave"


def destinos():
    """{campo do leitor: célula do destino} das linhas da tabela "| Do leitor | No JSON |"."""
    m = re.search(r"^\| Do leitor \| No JSON \|\n\|[-|]+\|\n((?:\|.*\n)+)", SKILL, re.M)
    linhas = [ln.strip("|").split("|") for ln in m.group(1).splitlines()] if m else []
    return {campo: destino.strip() for origem, destino in linhas for campo in re.findall(r"`(\w+)`", origem)}


class BlocosFixos(unittest.TestCase):
    def setUp(self):
        self.destinos = destinos()

    def test_cada_campo_do_leitor_tem_destino(self):
        campos = set()
        for arq in ("evolucao-anterior-ficticia.txt", "admissao-ficticia.txt"):
            leitos, _ = evolucao_anterior.ler(evolucao_anterior.linhas_do_arquivo(RAIZ / "tests" / "fixtures" / arq))
            for dados in leitos.values():
                campos |= set(dados)
        self.assertEqual(set(self.destinos), campos)

    def test_so_vai_com_a_mesma_chave_o_que_o_contrato_aceita(self):
        aceitos = set(contrato.carregar()["$defs"]["leito"]["properties"])
        mesma = {c for c, d in self.destinos.items() if d.startswith(MESMA_CHAVE)}
        self.assertEqual(mesma, set(self.destinos) & aceitos)
        self.assertTrue(mesma)


if __name__ == "__main__":
    unittest.main()
