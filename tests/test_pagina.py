# -*- coding: utf-8 -*-
"""Página de extração (extracao-web) × motor: o bloco da página e o motor rodando sobre o JSON que ela exporta têm
de dar os mesmos números. Precisa de node + playwright (Chromium); sem eles o teste é pulado.
Rodar: python3 -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import evolucao as motor  # noqa: E402
import evolucao_anterior  # noqa: E402
import validar  # noqa: E402

PAGINA = RAIZ / "extracao-web" / "extracao-controles-labs-prescricao.html"
FIXOS = RAIZ / "tests" / "fixtures" / "evolucao-anterior-ficticia.txt"


def _node_env():
    if not shutil.which("node") or not shutil.which("npm"):
        return None
    raiz_npm = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    env = dict(os.environ, NODE_PATH=raiz_npm)
    ok = subprocess.run(["node", "-e", "require('playwright')"], env=env, capture_output=True).returncode == 0
    return env if ok else None


ENV = _node_env()


@unittest.skipUnless(ENV, "sem node + playwright")
class Pagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", str(RAIZ / "tests" / "pagina" / "teste_pagina.js"), str(PAGINA)], env=ENV,
                           capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise unittest.SkipTest(f"Chromium não abriu: {r.stderr[-300:]}")
        cls.saida = json.loads(r.stdout)
        cls.bed = cls.saida["completo"]["beds"][0]
        cls.plantao = json.loads(cls.saida["completo"]["json"])

    maxDiff = None

    def do_motor(self, plantao):
        """As linhas de sinais vitais, balanço e laboratório que o motor escreve para o JSON da página."""
        r = motor.compute_leito(plantao["leitos"][0], plantao["meta"])
        return [linha for chave, titulo, linhas in r["secoes"] if chave in ("vitais", "laboratorio")
                for linha in [titulo] + (motor.compactar(linhas) if chave == "vitais" else linhas)]

    def da_pagina(self, texto):
        """As mesmas seções no bloco da página: o que fica entre a linha do paciente e a prescrição."""
        linhas = texto.split("\n")[1:]
        fim = linhas.index("Prescrição do dia:") if "Prescrição do dia:" in linhas else len(linhas)
        return [linha for linha in linhas[:fim] if linha]

    def bloco(self, cenario):
        """O bloco da página no cenário, depois de conferido linha a linha com o do motor."""
        saida = self.saida[cenario]
        linhas = self.da_pagina(saida["beds"][0]["texto"])
        self.assertEqual(linhas, self.do_motor(json.loads(saida["json"])))
        return linhas

    def pendencias(self, cenario):
        return "\n".join(self.saida[cenario]["beds"][0]["pend"])

    def test_bloco_da_pagina_igual_ao_motor(self):
        bloco = self.bloco("completo")
        self.assertIn("dreno penrose: 20 ml", bloco)  # a perda com o nome da folha
        self.assertEqual(bloco[-2:], ["BIC: NORA", "BH: + 1.056 ml"])

    def test_linha_do_paciente_igual_a_do_motor(self):
        texto, _ = motor.build(self.plantao)
        self.assertEqual(self.bed["texto"].split("\n")[0], texto.split("\n")[0])
        self.assertEqual(self.bed["titulo"], "07 - PACIENTE FICTICIO DE TESTE, 68M")

    def test_recorte_noturno_igual_ao_motor(self):
        plantao = json.loads(self.saida["noturno"]["json"])
        self.assertEqual((plantao["meta"]["janela"], plantao["meta"]["recorte"]), ("12 h noturno", "noturno"))
        self.assertEqual(sorted(plantao["leitos"][0]["vitais"]["PAS"]), ["01", "03", "05", "19", "21", "23"])
        self.assertEqual(self.bloco("noturno")[0], "Sinais vitais + balanço 12 h noturno:")

    def test_laboratorio_igual_ao_motor(self):
        bloco = self.bloco("laboratorio")
        self.assertEqual(bloco[bloco.index("Laboratório:"):], [
            "Laboratório:",
            "HB: 11,2 => 10,8 g/dl | PLAQ: 210.000 => 180.000 /mm3",
            "LEUCO: 16.200 => 18.400 /mm3 (seg 82% / bast 6%)",
            "UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl",
            "NA: 138 | K: 4,8",
            "Gaso venosa (31/12 22:10): pH 7,29 / pCO2 48 / pO2 38 / HCO3 20 / SatO2 ?",
            "Gaso venosa (01/01 ?): pH 7,30 / pCO2 44 / pO2 41",
            "Gaso arterial (01/01 05:40): pH 7,31 / pCO2 34 / pO2 78 / HCO3 17 / BE -8 / SatO2 94 / Lactato 3,1",
            "Gaso (01/01 11:00): pH 7,33 / pCO2 40",
            "Outros: PCR 210 => 180 / Lactato 2,4"])
        pend = self.pendencias("laboratorio")
        self.assertIn("Gasometria (01/01 ?): sem a hora da coleta", pend)
        self.assertIn("Gasometria (01/01 ?): sem o tipo na folha, saiu venosa pelo pO2 41", pend)
        self.assertIn("Gasometria (01/01 11:00): sem o tipo na folha e sem pO2", pend)

    def test_folha_parcial_leva_a_janela_real_e_o_suporte_atual(self):
        bloco = self.bloco("folha_parcial")
        self.assertEqual(bloco[0], "Sinais vitais 07 - 19 h + balanço 07 - 18 h:")
        self.assertIn("SpO2: 96 - 96 %", bloco)
        self.assertIn("Sup O2: CNAF 50 L/min FiO2 40%", bloco)
        self.assertIn("cateter O2 2 L/min => CNAF 50 L/min FiO2 40%", self.pendencias("folha_parcial"))

    def test_so_balanco(self):
        bloco = self.bloco("so_balanco")
        self.assertEqual(bloco, ["Balanço 24 h:", "Dieta: VO", "Evacuação: 150 ml", "Diurese: 826 ml",
                                 "resíduo gástrico: 50 ml", "BH: - 426 ml"])
        pend = self.pendencias("so_balanco")
        self.assertIn('"xyz" fora do dicionário do motor', pend)
        self.assertIn("diurese: 1 célula(s) sem hora legível (100 ml)", pend)

    def test_so_vitais(self):
        bloco = self.bloco("so_vitais")
        self.assertEqual(bloco, [
            "Sinais vitais + balanço 24 h:", "PAS: 120 - 88 mmHg [1x < 90]", "PAD: ? - ? mmHg",
            "PAM: 80 - 60 mmHg [1x < 65]",
            "FC: 88 - 88 bpm", "FR: 18 - 18 rpm", "SpO2: ? - ? %", "TAX: 38,2 - 36,5 ºC [1x > 37,8]",
            "Dx: 250 mg/dl [1x > 180]", "Sup O2: VM PCV PEEP 8 FiO2 40%", "Dieta: Enteral 50 ml/h"])
        pend = self.pendencias("so_vitais")
        self.assertIn("1 linha(s) sem hora legível", pend)
        self.assertIn("PAM 40", pend)
        self.assertIn('"PCV PEEP 8 FiO2 40%" saiu como VM', pend)
        self.assertEqual(self.saida["so_vitais"]["beds"][0]["flags"], ["PAM ≤ 55 (mín 40, hora ilegível)"])

    def test_afericao_sem_hora_conta_so_nos_flags_criticos(self):
        bloco = self.bloco("sem_hora")
        self.assertIn("PAM: 80 - 80 mmHg", bloco)
        self.assertEqual(json.loads(self.saida["sem_hora"]["json"])["leitos"][0]["vitais"]["PAM"], {"07": 80})
        self.assertEqual(self.saida["sem_hora"]["beds"][0]["flags"],
                         ["PAM < 65 em 3x (3 com hora ilegível)", "PAM ≤ 55 (mín 40, hora ilegível)"])
        # no recorte de 12 h não dá para saber se a linha é do turno: fica só na pendência
        self.assertEqual(self.saida["sem_hora_recorte"]["beds"][0]["flags"], [])
        self.assertIn("PAM 40", self.pendencias("sem_hora_recorte"))

    def test_flags_de_fc_spo2_e_dx_contam_a_afericao_sem_hora(self):
        self.assertEqual(self.saida["sem_hora_fc_spo2_dx"]["beds"][0]["flags"], [
            "FC > 100 em 3x (2 com hora ilegível) com PAM < 65 (hora ilegível)",
            "SpO2 < 92 em 3x com O2 (2 com hora ilegível)",
            "Dx > 250 em 3x (2 com hora ilegível)"])

    def test_diferencial_da_mesma_coleta_escrita_de_outro_jeito(self):
        for cenario in ("dif_sem_data", "dif_ano_so_no_leuco", "dif_hora_so_no_leuco"):
            with self.subTest(cenario):
                self.assertIn("LEUCO: 18.400 /mm3 (seg 82% / bast 6%)", self.bloco(cenario))
                self.assertNotIn("fora da linha do LEUCO", self.pendencias(cenario))

    def test_diferencial_de_outra_coleta_vai_para_as_pendencias(self):
        self.assertIn("LEUCO: 16.200 => 18.400 /mm3 (seg 82%)", self.bloco("dif_outra_coleta"))
        pend = self.pendencias("dif_outra_coleta")
        self.assertIn("SEG 80% (31/12) fora da linha do LEUCO", pend)
        self.assertIn("BAST 9% (31/12) fora da linha do LEUCO", pend)
        self.assertIn("LEUCO: 18.400 /mm3 (bast 6%)", self.bloco("dif_leuco_sem_data"))
        self.assertIn("SEG 82% (01/01) fora da linha do LEUCO", self.pendencias("dif_leuco_sem_data"))

    def test_dx_e_spo2_ilegiveis(self):
        bloco = self.bloco("dx_ilegivel")
        self.assertIn("SpO2: ? - ? % (AA)", bloco)
        self.assertIn("Dx: ? / ? mg/dl", bloco)

    def test_tabelas_da_pagina_iguais_as_do_motor(self):
        sinal = {"lt": "<", "gt": ">"}
        self.assertEqual(self.saida["limiares"],
                         {v: [[sinal[c], n] for c, n, _ in regras] for v, regras in motor.LIMIARES.items()})
        self.assertEqual(list(self.saida["canon"].items()), list(motor.CANON.items()))

    def test_limiares_novos_e_duvida_fora_do_bloco(self):
        bloco = self.bed["texto"]
        self.assertIn("[1x < 70]", bloco)
        self.assertIn("[2x > 37,8]", bloco)
        self.assertIn("SpO2: 94 - 90 % (2L) [1x < 92]", bloco)  # suporte antes do flag, como o motor
        self.assertNotRegex(bloco, r"(?i)\(revisar|confirmar\)|⚠")
        self.assertTrue(any("leitura incerta" in p for p in self.bed["pend"]))
        self.assertTrue(any("BIC \"NORA\"" in p for p in self.bed["pend"]))

    def test_conta_pelas_celulas_e_rodape_so_confere(self):
        self.assertNotIn("Ingesta hídrica", self.bed["texto"])
        self.assertIn("BH: + 1.056 ml", self.bed["texto"])
        self.assertTrue(any("rodapé Ganhos diz 1.836, células somam 1.736" in p for p in self.bed["pend"]))

    def test_bomba_da_pagina_vira_infusoes_no_motor(self):
        """A diluição da prescrição entra em `infusoes_continuas`; a vazão é a série que a página pôs em `ganhos`."""
        leito = dict(self.plantao["leitos"][0], infusoes_continuas=[{"droga": "Noradrenalina", "ampolas": 4,
                                                                     "diluente_ml": 234}], peso_kg=70)
        del leito["outros_balanco"]
        linhas = self.do_motor({"meta": self.plantao["meta"], "leitos": [leito]})
        self.assertEqual(linhas[-3:], ["BH: + 1.056 ml", "Infusões:", "-- Noradrenalina: 0,05 mcg/kg/min"])

    def test_json_no_contrato(self):
        """O que a página lê + os blocos fixos da evolução anterior + a ficha = plantão que o validador aceita."""
        leitos, _ = evolucao_anterior.ler(FIXOS.read_text(encoding="utf-8").splitlines())
        anterior = leitos["99"]
        fixos = {c: anterior[c] for c in ("problemas", "historia", "antecedentes", "muc", "dispositivos", "uso",
                                          "exames_complementares")}
        fontes = {"blocos_fixos": {"documento": anterior["documento"], "data": anterior["data"]}}
        for cenario in ("completo", "laboratorio"):
            with self.subTest(cenario):
                plantao = json.loads(self.saida[cenario]["json"])
                meta, leito = plantao["meta"], plantao["leitos"][0]
                self.assertEqual(meta, {"contrato": 2, "unidade": "UTI 2", "data": "01/01/2026", "turno": "diurno",
                                        "janela": "24 h", "data_prescricao": "01/01"})
                self.assertEqual(list(leito["vitais"]["PAS"]), list(motor.SLOTS))  # horas na ordem da folha
                self.assertEqual(leito["vitais"]["SpO2"]["23"], "?")
                self.assertEqual(set(leito) & set(fixos), set())  # a página não lê os blocos fixos
                completo = dict(fixos, **leito, fontes=fontes, dia_uti="D3 UTI",
                                ficha={"infusoes": [], "sistemas": [], "vigiar": [], "lab": []})
                erros, _ = validar.validar({"meta": meta, "leitos": [completo]})
                self.assertEqual(erros, [])


if __name__ == "__main__":
    unittest.main()
