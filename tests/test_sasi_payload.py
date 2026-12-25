# -*- coding: utf-8 -*-
"""Exemplos da skill sasi-ingest-export: o payload segue o contrato do banco e as doses são as do motor.

Rodar: python3 -m unittest discover -s tests -p test_sasi_payload.py
"""
import json
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import motor  # noqa: E402

SKILL = RAIZ / "skills" / "sasi-ingest-export"


def vocabulario():
    """Códigos de `tipo` escritos na seção Vocabulário da referência do banco."""
    texto = (SKILL / "references" / "08-p0-banco-10ago.md").read_text(encoding="utf-8")
    secao = re.split(r"^## ", texto.split("## Vocabulário", 1)[1], flags=re.M)[0]
    return set(re.findall(r"`([a-z0-9_]+)`", secao.split("Fora do vocabulário")[0]))


class Payload(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((SKILL / "assets" / "payload-example.json").read_text(encoding="utf-8"))
        self.eventos = {e["tipo"]: e for e in self.payload["eventos_clinicos"]}

    def test_cada_evento_tem_tipo_do_vocabulario(self):
        self.assertEqual(set(self.eventos) - vocabulario(), set())

    def test_dose_do_evento_e_a_do_motor(self):
        for tipo, droga in (("nor_dose", "Noradrenalina"), ("vaso_dose", "Vasopressina")):
            with self.subTest(tipo):
                bomba = next(b for b in self.payload["evolucao_snapshot"]["dvas"] if b["droga"] == droga)
                d = motor.bic.achar(droga)
                massa = bomba.get("diluicao_mg") or bomba.get("diluicao_UI")
                conc = motor.bic.concentracao(d, massa / d["mg"], volume_final_ml=bomba["diluicao_ml"])
                kg = re.search(r"(\d+) ?kg", self.eventos["nor_dose"]["source_text"]).group(1)
                dose = motor.bic.arred(motor.bic.dose(d, conc, bomba["vazao_ml_h"], float(kg)), motor.bic.casas(d))
                self.assertEqual(self.eventos[tipo]["valor_num"], float(dose))

    def test_antibiotico_leva_a_data_de_inicio(self):
        for atb in self.payload["evolucao_snapshot"]["infecto"]["atbs_ativas"]:
            self.assertNotIn("dia_terapia", atb)
            self.assertRegex(atb["data_inicio"], r"^\d{4}-\d\d-\d\d$")

    def test_exemplo_do_motor_no_skill_roda(self):
        texto = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        leito = json.loads(re.search(r"```json\n(.*?)```", texto, re.S).group(1))
        saida, _ = motor.build(leito)
        for linha in ("PAM: 90 - 60 mmHg", "Diurese: 300 ml", "BH: - 200 ml",
                      "-- Noradrenalina: 0,06 => 0,09 mcg/kg/min"):
            self.assertIn(linha, saida)


if __name__ == "__main__":
    unittest.main()
