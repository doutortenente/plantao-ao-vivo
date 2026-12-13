# -*- coding: utf-8 -*-
"""Casos sintéticos para auditoria clínica conservadora."""
import copy
import json
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import validar_clinico as V  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))


class AuditoriaClinica(unittest.TestCase):
    def test_exemplo_ficticio_nao_tem_divergencia_nova(self):
        self.assertEqual(V.auditar(EXEMPLO), [])

    def test_dispositivo_divergente_bloqueia(self):
        dados = copy.deepcopy(EXEMPLO)
        dados["leitos"][0]["ficha"]["disp"] = "TQT"
        self.assertTrue(any("dispositivos" in e for e in V.auditar(dados)))

    def test_hd_divergente_bloqueia(self):
        dados = copy.deepcopy(EXEMPLO)
        dados["leitos"][0]["ficha"]["hd"] = "Outra hipótese"
        self.assertTrue(any("hd" in e for e in V.auditar(dados)))

    def test_alergia_desconhecida_exige_revisao(self):
        dados = copy.deepcopy(EXEMPLO)
        dados["leitos"][0]["alergia"] = "?"
        self.assertTrue(any("alergia" in e for e in V.auditar(dados)))

    def test_sem_ficha_nao_quebra(self):
        dados = copy.deepcopy(EXEMPLO)
        dados["leitos"][0].pop("ficha")
        self.assertEqual(V.auditar(dados), [])  # responsabilidade do validador estrutural

    def test_estrutura_invalida(self):
        self.assertTrue(V.auditar({"leitos": "errado"}))


if __name__ == "__main__":
    unittest.main()
