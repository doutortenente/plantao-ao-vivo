# -*- coding: utf-8 -*-
"""Página de extração (extracao-web) × motor: o bloco da página e o motor rodando sobre o JSON que ela exporta têm
de dar os mesmos números. Precisa de node + playwright (Chromium); sem eles o teste é pulado.
Rodar: python3 -m unittest discover -s tests"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import evolucao as motor  # noqa: E402
import evolucao_anterior  # noqa: E402
import validar  # noqa: E402

PAGINA = RAIZ / "extracao-web" / "extracao-controles-labs-prescricao.html"
CASOS_DE_SUPORTE = json.loads((RAIZ / "tests" / "fixtures" / "suporte-casos.json").read_text(encoding="utf-8"))
REAL = os.environ.get("PLANTAO_REAL")  # a pasta das evoluções reais, fora do repositório (tests/test_plantao_real.py)
FIXOS = RAIZ / "tests" / "fixtures" / "evolucao-anterior-ficticia.txt"


def _node_env():
    if not shutil.which("node") or not shutil.which("npm"):
        return None
    raiz_npm = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    env = dict(os.environ, NODE_PATH=raiz_npm)
    ok = subprocess.run(["node", "-e", "require('playwright')"], env=env, capture_output=True).returncode == 0
    return env if ok else None


ENV = _node_env()
SEM_CHROMIUM = 77  # saída do teste_pagina.js quando o navegador não abre


def ler_pagina(pagina, env, *textos):
    """As saídas da página nos cenários; `textos`: arquivo com mais textos de suporte. Só o Chromium que não abre pula o
    teste; página quebrada reprova."""
    r = subprocess.run(["node", str(RAIZ / "tests" / "pagina" / "teste_pagina.js"), str(pagina), *textos], env=env,
                       capture_output=True, text=True, timeout=120)
    if r.returncode == SEM_CHROMIUM:
        raise unittest.SkipTest(f"Chromium não abriu: {r.stderr[-300:]}")
    if r.returncode:
        raise AssertionError(f"a página falhou nos cenários: {r.stderr[-1000:]}")
    return json.loads(r.stdout)


@unittest.skipUnless(ENV, "sem node + playwright")
class Leitura(unittest.TestCase):
    def resultado(self, pagina, env):
        try:
            ler_pagina(pagina, env)
        except unittest.SkipTest:
            return "pulado"
        except AssertionError:
            return "reprovado"
        return "lido"

    def test_pagina_quebrada_reprova(self):
        if self.resultado(PAGINA, ENV) == "pulado":
            self.skipTest("Chromium não abriu")
        inteira = PAGINA.read_text(encoding="utf-8")
        inicio = "function linhasVitais("
        self.assertEqual(inteira.count(inicio), 1)
        corpo = inteira.index("{", inteira.index(inicio)) + 1
        for erro in ('throw new Error("quebrada");', "var = ;"):
            with self.subTest(erro), tempfile.TemporaryDirectory() as pasta:
                quebrada = Path(pasta) / "pagina.html"
                quebrada.write_text(inteira[:corpo] + erro + inteira[corpo:], encoding="utf-8")
                self.assertEqual(self.resultado(quebrada, ENV), "reprovado")

    def test_sem_chromium_pula(self):
        self.assertEqual(self.resultado(PAGINA, dict(ENV, CHROMIUM="/nao/existe/chromium")), "pulado")


@unittest.skipUnless(ENV, "sem node + playwright")
class Pagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saida = ler_pagina(PAGINA, ENV)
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
        self.assertEqual(bloco[-2:], ["dreno penrose: 20 ml", "BH: + 1.056 ml"])  # a perda com o nome da folha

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

    def test_suporte_ilegivel_entre_duas_leituras_iguais_nao_e_troca(self):
        self.assertIn("SpO2: 96 - 96 % (cateter O2 2 L/min)", self.bloco("suporte_ilegivel_no_meio"))
        pend = self.pendencias("suporte_ilegivel_no_meio")
        self.assertIn("Suporte de O2 com leitura ilegível", pend)
        self.assertNotIn("Suporte de O2 mudou na janela", pend)
        pend = self.pendencias("suporte_ilegivel_e_troca")
        self.assertIn("Suporte de O2 com leitura ilegível", pend)
        self.assertIn("Suporte de O2 mudou na janela (AA => cateter O2 2 L/min)", pend)

    def test_suporte_atual_igual_ao_motor(self):
        """A lista que o motor cumpre (test_evolucao_formato.py), pela função da página e pelo bloco inteiro."""
        for i, caso in enumerate(CASOS_DE_SUPORTE):
            sup = caso["texto"]
            with self.subTest(sup):
                self.assertEqual(self.saida["suporte"][i], [caso["vm"], caso["linha_propria"]])
                bloco = self.bloco(f"suporte_{i}")
                self.assertEqual(f"Sup O2: {sup}" in bloco, caso["linha_propria"])
                self.assertEqual("SpO2: 96 - 96 %" in bloco, caso["linha_propria"])
                sem_spo2 = self.bloco(f"suporte_{i}_sem_spo2")  # sem o parêntese do SpO2, o suporte vai na linha dele
                self.assertEqual([linha[:8] for linha in sem_spo2].count("Sup O2: "), 1)
                avisos = validar._suporte({"sup_o2": sup}, "L07")
                self.assertEqual(len(avisos), int("historia" in caso or "plano" in caso))
                self.assertEqual([p for p in self.pendencias(f"suporte_{i}").split("\n") if "`sup_o2`" in p],
                                 [a.replace("L07: ", "") for a in avisos])

    def test_suporte_com_historia_mostra_o_aviso_do_validador(self):
        self.assertEqual(self.saida["historia"].replace("\\/", "/"), validar.HISTORIA_DO_SUPORTE.pattern)
        self.assertEqual(self.saida["pressao"].replace("\\/", "/"), validar.PRESSAO_DO_SUPORTE.pattern)
        self.assertEqual(self.saida["plano"].replace("\\/", "/"), validar.PLANO_DO_SUPORTE.pattern)
        for i in range(4):
            leito = json.loads(self.saida[f"suporte_historia_{i}"]["json"])["leitos"][0]
            with self.subTest(leito["sup_o2"]):
                [aviso] = [a for a in validar.validar_leito(self.completo(leito))[1] if "`sup_o2` com história" in a]
                self.assertIn(aviso.replace("L07: ", ""), self.pendencias(f"suporte_historia_{i}").split("\n"))
                self.assertIn(f"Sup O2: {leito['sup_o2']}", self.saida[f"suporte_historia_{i}"]["beds"][0]["texto"])

    def completo(self, leito):
        """O leito da página com o que quem monta o plantão completa, do exemplo."""
        exemplo = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        return dict(exemplo["leitos"][0], leito=leito["leito"], sup_o2=leito["sup_o2"])

    def test_suporte_so_pela_modalidade_pede_conferencia(self):
        self.assertIn('Suporte "PCV PEEP 8 FiO2 40%" saiu como VM pela modalidade', self.pendencias("so_vitais"))
        for i, caso in enumerate(CASOS_DE_SUPORTE):
            if caso["texto"] in ("TOT, PCV", "PSV por TQT", "VMI por TOT, PCV", "VMNI", "BiPAP PCV 14 x 6"):
                with self.subTest(caso["texto"]):
                    self.assertNotIn("pela modalidade", self.pendencias(f"suporte_{i}"))
        self.assertIn("Sup O2: VM PEEP 8 FiO2 40%", self.bloco("suporte_so_peep"))
        self.assertIn('Suporte "PEEP 8 FiO2 40%" saiu como VM pela PEEP', self.pendencias("suporte_so_peep"))

    def test_dessaturacao_em_ar_ambiente_nao_conta_como_com_o2(self):
        self.assertIn("SpO2: 90 - 90 % (AA) [12x < 92]", self.bloco("dessaturacao_em_ar_ambiente"))
        self.assertEqual(self.saida["dessaturacao_em_ar_ambiente"]["beds"][0]["flags"], [])

    @unittest.skipUnless(REAL, "sem PLANTAO_REAL (pasta das evoluções reais)")
    def test_suporte_das_evolucoes_reais_igual_ao_motor(self):
        lidos = []  # (arquivo e linha, texto do suporte): o texto fica fora da tela
        for arquivo in sorted(Path(REAL).rglob("*.docx")):
            for n, linha in enumerate(evolucao_anterior.linhas_do_arquivo(arquivo), start=1):
                m = re.match(r"\s*(?:Sup\.? O2:\s*(?P<linha>.+?)|SpO2:.*?\((?P<parentese>[^)]+)\).*)\s*$", linha)
                if m:
                    lidos.append((f"{arquivo.name}:{n}", m["linha"] or m["parentese"], bool(m["linha"])))
        self.assertTrue(lidos)
        with tempfile.TemporaryDirectory() as pasta:
            textos = Path(pasta) / "textos.json"
            textos.write_text(json.dumps([t for _, t, _ in lidos]), encoding="utf-8")
            da_pagina = ler_pagina(PAGINA, ENV, str(textos))["suporte"][len(CASOS_DE_SUPORTE):]
        for (onde, sup, propria), visto in zip(lidos, da_pagina, strict=True):
            with self.subTest(onde):
                self.assertEqual(visto, [motor.suporte.eh_vm(sup), motor.suporte.linha_propria(sup)])
                self.assertEqual(visto[1], propria)  # a linha em que ele escreveu

    def test_coleta_da_gasometria_escrita_de_varios_jeitos(self):
        bloco = self.bloco("coleta_lida")
        horas = ["05:00", "06:00", "07:40", "08:00", "09:40", "10:40", "11:40", "12:40"]
        self.assertEqual(bloco[1:], [f"Gaso arterial (01/01 {h}): pH 7,3{i}" for i, h in enumerate(horas)])
        self.assertNotIn("da coleta", self.pendencias("coleta_lida"))

    def test_coleta_incompleta_cita_o_texto_lido(self):
        self.assertEqual(self.bloco("coleta_incompleta")[1:], [
            "Gaso arterial (01/01 ?): pH 7,30", "Gaso arterial (01/01 ?): pH 7,31", "Gaso arterial (?): pH 7,32",
            "Gaso arterial (?): pH 7,33", "Gaso arterial (?): pH 7,34", "Gaso arterial (?): pH 7,35"])
        self.assertEqual([p for p in self.saida["coleta_incompleta"]["beds"][0]["pend"] if "da coleta" in p], [
            'Gasometria (01/01 ?): sem a hora da coleta, lido "01/01 5h4"; ler na folha.',
            'Gasometria (01/01 ?): sem a hora da coleta, lido "01/01 25:00"; ler na folha.',
            'Gasometria (?): sem a data da coleta, lido "05:40"; ler na folha.',
            'Gasometria (?): sem a data e a hora da coleta, lido "2026-01-01"; ler na folha.',
            'Gasometria (?): sem a data e a hora da coleta, lido "manhã"; ler na folha.',
            "Gasometria (?): sem a data e a hora da coleta; ler na folha."])

    def test_item_de_gasometria_lido_entre_os_exames_vai_para_as_pendencias(self):
        self.assertEqual(self.bloco("gaso_entre_exames"), ["Laboratório:", "Outros: PCR 180"])
        self.assertIn("Lido entre os exames, fora do bloco: PH 7,31 (01/01 05:40), 7,35 (01/01 18:00) / pO2 80 (01/01) / "
                      "pCO2 34 (sem data) / HCO3- 17 (01/01) / BE-ecf -8 (01/01) / SatO2 94 (01/01) / pH da urina 5,5 "
                      "(01/01). Conferir na folha se é da gasometria ou da urina.", self.pendencias("gaso_entre_exames"))

    def test_hora_antes_da_data_ordena_a_serie(self):
        self.assertEqual(self.bloco("lab_hora_antes_da_data"), ["Laboratório:", "UR: 58 => 72 => 58 mg/dl"])

    def test_hora_de_quatro_digitos_e_lida_na_gasometria(self):
        self.assertEqual(self.bloco("gaso_hhmm")[1:], [
            "Gaso arterial (01/01 05:40): pH 7,31", "Gaso arterial (01/01 07:00): pH 7,32",
            "Gaso arterial (01/01 11:30): pH 7,33", "Gaso arterial (01/01 18:00): pH 7,30",
            "Gaso arterial (01/01 20:26): pH 7,34"])
        self.assertNotIn("da coleta", self.pendencias("gaso_hhmm"))

    def test_quatro_digitos_que_podem_ser_o_ano_nao_viram_hora_no_rotulo(self):
        self.assertEqual(self.bloco("gaso_hhmm_duvida")[1:], [
            "Gaso arterial (01/01 ?): pH 7,32", "Gaso arterial (01/01 ?): pH 7,31", "Gaso arterial (01/01 ?): pH 7,30"])
        self.assertIn('lido "01/01 2026"', self.pendencias("gaso_hhmm_duvida"))

    def test_hora_de_quatro_digitos_ordena_a_serie(self):
        self.assertEqual(self.bloco("lab_hhmm"), [
            "Laboratório:", "UR: 58 => 58 mg/dl | CR: 1,3 => 1,7 mg/dl", "NA: 138 | K: 3,0", "Outros: PCR 210 => 180"])

    def test_item_de_gasometria_com_outro_nome_vai_para_as_pendencias(self):
        self.assertEqual(self.bloco("gaso_outros_nomes"), ["Laboratório:", "K: 16 | MG: 15", "Outros: PCR 17"])
        self.assertIn(" / ".join(f"{nome} {i} (01/01)" for i, nome in enumerate((
            "PaO2", "PaCO2", "PvO2", "PvCO2", "SaO2", "SvO2", "Bicarbonato", "pH arterial", "pH venoso", "Excesso de base",
            "Excesso de bases", "pO₂", "pCO²", "HCO₃⁻"), 1)) + ". Conferir na folha", self.pendencias("gaso_outros_nomes"))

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
            "Dx: 250 mg/dl [1x > 180]", "Sup O2: PCV PEEP 8 FiO2 40%", "Dieta: Enteral 50 ml/h"])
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

    def test_a_mesma_coleta_escrita_de_dois_jeitos_entra_uma_vez_na_serie(self):
        bloco = self.bloco("lab_repetido")
        self.assertEqual(bloco[bloco.index("Laboratório:") + 1:], [
            "HB: 11,2 => 10,8 g/dl | PLAQ: 180.000 => 180.000 /mm3",  # 05:40 e 18:00 são duas coletas
            "UR: 72 => 58 mg/dl | CR: 1,3 => 1,7 mg/dl",
            "Outros: PCR 180"])

    def test_rotulo_do_endovenoso_so_nas_pendencias(self):
        self.assertEqual(self.bloco("rotulos_ev"), ["Balanço 24 h:", "Dieta: VO", "BH: + 156 ml"])
        leito = json.loads(self.saida["rotulos_ev"]["json"])["leitos"][0]
        self.assertNotIn("outros_balanco", leito)
        self.assertEqual([g["nome"] for g in leito["ganhos"]], ["EV SF", "EV NORA"])
        pend = self.pendencias("rotulos_ev")
        self.assertIn('BIC "SF"', pend)
        self.assertIn('BIC "NORA": rótulo manuscrito compatível com vasoativa', pend)
        self.assertEqual(self.saida["rotulos_ev"]["beds"][0]["flags"], ["BIC compatível com vasoativa: NORA"])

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
        linhas = self.do_motor({"meta": self.plantao["meta"], "leitos": [leito]})
        self.assertEqual(linhas[-3:], ["BH: + 1.056 ml", "Infusões:", "-- Noradrenalina: 0,05 mcg/kg/min"])
        self.assertEqual(self.erros_do_validador(self.plantao["meta"], leito), [])

    def erros_do_validador(self, meta, leito):
        """O que a página lê + os blocos fixos da evolução anterior + a ficha, no validador."""
        leitos, _ = evolucao_anterior.ler(FIXOS.read_text(encoding="utf-8").splitlines())
        anterior = leitos["99"]
        fixos = {c: anterior[c] for c in ("problemas", "historia", "antecedentes", "muc", "dispositivos", "uso",
                                          "exames_complementares")}
        self.assertEqual(set(leito) & set(fixos), set())  # a página não lê os blocos fixos
        completo = dict(fixos, **leito, dia_uti="D3 UTI",
                        fontes={"blocos_fixos": {"documento": anterior["documento"], "data": anterior["data"]}},
                        ficha={"infusoes": [], "sistemas": [], "vigiar": [], "lab": []})
        return validar.validar({"meta": meta, "leitos": [completo]})[0]

    def test_json_no_contrato(self):
        for cenario in ("completo", "laboratorio"):
            with self.subTest(cenario):
                plantao = json.loads(self.saida[cenario]["json"])
                meta, leito = plantao["meta"], plantao["leitos"][0]
                self.assertEqual(meta, {"contrato": 2, "unidade": "UTI 2", "data": "01/01/2026", "turno": "diurno",
                                        "janela": "24 h", "data_prescricao": "01/01"})
                self.assertEqual(list(leito["vitais"]["PAS"]), list(motor.SLOTS))  # horas na ordem da folha
                self.assertEqual(leito["vitais"]["SpO2"]["23"], "?")
                self.assertEqual(self.erros_do_validador(meta, leito), [])


if __name__ == "__main__":
    unittest.main()
