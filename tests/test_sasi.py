# -*- coding: utf-8 -*-
"""Os arquivos do SASI (plantao_ao_vivo/entrega/sasi.py): os números são os do motor, a janela sai da data e do
turno do plantão, e o comando só escreve arquivo (não grava no Supabase). Rodar: uv run pytest"""
import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from plantao_ao_vivo import etapas, pipeline_registry
from plantao_ao_vivo.entrega import sasi
from plantao_ao_vivo.motor import build_passagem as motor
from test_pipelines import DADOS, kedro, pasta_com

SERIES = [
    ("PAM", {"07": 90, "09": 64, "11": 60, "13": 73}),
    ("PAM", [90, 64, "?", 60]),
    ("FC", {"07": [96, 104], "09": 98, "11": "?"}),
    ("FR", [18, 22, 24, 20]),
    ("SpO2", {"07": 94, "09": 91, "11": "?", "13": 96}),
    ("TAX", [37.9, 38.25, 35.4, 36.55]),
    ("Dx", {"07": 212, "11": 68, "17": "< 20", "23": 140}),
    ("Dx", ["> 500", 181, 90]),
    ("PAS", ["120", "88,0", 132.4]),
    ("FC", [100, 100.4, 100.6]),
]


def pronto(dados=DADOS):
    return etapas.validar(copy.deepcopy(dados))[0]


def do_exemplo(**meta):
    """O arquivo do leito do exemplo, com a meta mudada (turno="noturno", recorte=...)."""
    dados = copy.deepcopy(DADOS)
    dados["meta"].update(meta)
    plantao = pronto(dados)
    return sasi.do_leito(plantao["leitos"][0], plantao["meta"]), plantao


class ContagemDoMotor(unittest.TestCase):
    """`contagem_vital` e `resumo_vital` contam a mesma série: os números de um são o texto do outro."""

    def test_maximo_minimo_e_vezes_fora_batem_com_o_texto(self):
        casos = SERIES + [(nome, dados) for nome, dados in DADOS["leitos"][0]["vitais"].items()]
        for nome, dados in casos:
            with self.subTest(nome=nome, dados=dados):
                tmax, tmin, flags, _, _ = motor.resumo_vital(nome, dados)
                c = motor.contagem_vital(nome, dados)
                for texto, numero in ((tmax, c["max"]), (tmin, c["min"])):
                    if numero is None:
                        self.assertRegex(texto, r"^[<>] ")
                    else:
                        self.assertEqual(motor._fmt_v(nome, numero), texto)
                rotulos = [rotulo for _, _, rotulo in motor.LIMIARES[nome]]
                self.assertEqual([f"[{vezes}x {rotulo}]" for (_, _, vezes), rotulo in zip(c["fora"], rotulos) if vezes],
                                 flags)
                self.assertTrue(all(vezes <= c["n"] for _, _, vezes in c["fora"]))

    def test_conta_so_a_afericao_legivel(self):
        c = motor.contagem_vital("PAM", [90, "?", None, 60])
        self.assertEqual((c["n"], c["ilegiveis"]), (2, 1))

    def test_sem_as_afericoes_nao_ha_contagem(self):
        for dados in ({"max": 90, "min": 60}, {"max": 90, "min": 60, "flag": 2}, {"manhã": 90}, "90 - 60", [],
                      ["?", "?"], None):
            with self.subTest(dados=dados):
                self.assertIsNone(motor.contagem_vital("PAM", dados))

    def test_as_horas_do_balanco_sao_as_do_debito_urinario(self):
        for meta in ({}, {"turno": "noturno"}):
            with self.subTest(meta=meta):
                arquivo, plantao = do_exemplo(**meta)
                conta = motor.compute_leito(plantao["leitos"][0], plantao["meta"])
                self.assertEqual(arquivo["evolucao_snapshot"]["renal"]["diureseHoras"], conta["debito"]["horas"])


class Leito(unittest.TestCase):
    def setUp(self):
        self.arquivo, self.plantao = do_exemplo()
        self.texto = etapas.calcular(DADOS)[0]

    def test_uma_linha_por_sinal_vital_com_a_linha_do_motor(self):
        linhas = self.arquivo["janelas_24h"]
        self.assertEqual([l["tipo"] for l in linhas], ["pas", "pad", "pam", "fc", "fr", "spo2", "temp", "dx"])
        for linha in linhas:
            self.assertIn(linha["source_text"], self.texto)
        pam = linhas[2]
        self.assertEqual(pam["source_text"], "PAM: 90 - 60 mmHg [2x < 65]")
        self.assertEqual((pam["valor_max"], pam["valor_min"], pam["n_total"]), (90, 60, 12))
        self.assertEqual((pam["n_fora_baixo"], pam["limiar_baixo"], pam["n_fora_alto"], pam["limiar_alto"]),
                         (2, 65, None, None))
        tax = linhas[6]
        self.assertEqual((tax["valor_max"], tax["valor_min"]), (38.2, 36.4))
        self.assertEqual((tax["n_fora_baixo"], tax["limiar_baixo"], tax["n_fora_alto"], tax["limiar_alto"]),
                         (0, 35.5, 2, 37.8))
        dx = linhas[7]
        self.assertEqual((dx["n_total"], dx["n_fora_alto"], dx["limiar_alto"], dx["n_fora_baixo"], dx["limiar_baixo"]),
                         (4, 1, 180, 0, 70))

    def test_as_linhas_cabem_nas_regras_da_tabela(self):
        """As checagens da janelas_24h no banco do SASI (lidas em 11/12/2026)."""
        for linha in self.arquivo["janelas_24h"]:
            with self.subTest(tipo=linha["tipo"]):
                self.assertGreaterEqual(linha["valor_max"], linha["valor_min"])
                self.assertGreater(linha["janela_fim"], linha["janela_inicio"])
                for lado in ("baixo", "alto"):
                    vezes, limiar = linha[f"n_fora_{lado}"], linha[f"limiar_{lado}"]
                    self.assertTrue(vezes is None or vezes <= linha["n_total"])
                    self.assertTrue(not vezes or limiar is not None)
                self.assertEqual(linha["fonte"], "claude_ocr")
                self.assertIsNone(linha["confidence"])

    def test_diurno_e_a_folha_que_fechou_de_manha(self):
        for linha in self.arquivo["janelas_24h"]:
            self.assertEqual((linha["janela_inicio"], linha["janela_fim"]),
                             ("2025-12-31T07:00:00-03:00", "2026-01-01T07:00:00-03:00"))
        self.assertEqual(self.arquivo["warnings"], ["SpO2: 1 aferição(ões) ilegível(is) fora da contagem"])

    def test_identidade_como_o_sasi_escreve(self):
        self.assertEqual(self.arquivo["target"], {"uti": "UTI2", "leito": "UTI2-L99", "paciente_id": None})
        snapshot = self.arquivo["evolucao_snapshot"]
        self.assertEqual((snapshot["data_plantao"], snapshot["turno"]), ("2026-01-01", "diurna"))
        self.assertEqual(self.arquivo["plantao"]["nome"], DADOS["leitos"][0]["nome"])

    def test_hemo_e_renal_sao_os_numeros_do_texto(self):
        snapshot = self.arquivo["evolucao_snapshot"]
        self.assertEqual(snapshot["hemo"], {"pa_sys_min": "88", "pa_sys_max": "132", "pa_dia_min": "47",
                                            "pa_dia_max": "70", "pam1": "60", "pam2": "90", "fc_min": "88",
                                            "fc_max": "112"})
        self.assertEqual(snapshot["renal"], {"diurese": "1450", "diureseHoras": "24", "bh": "400"})
        for linha in ("PAS: 132 - 88 mmHg", "PAD: 70 - 47 mmHg", "PAM: 90 - 60 mmHg", "FC: 112 - 88 bpm",
                      "Diurese: 1.450 ml", "ml/kg/h em 24 h", "BH: + 400 ml"):
            self.assertIn(linha, self.texto)

    def test_bh_negativo_sai_com_o_sinal(self):
        dados = copy.deepcopy(DADOS)
        dados["leitos"][0]["ganhos"] = [{"nome": "dieta", "ml": 100}]
        dados["leitos"][0].pop("conferencia_enfermagem", None)
        plantao = pronto(dados)
        arquivo = sasi.do_leito(plantao["leitos"][0], plantao["meta"])
        self.assertEqual(arquivo["evolucao_snapshot"]["renal"]["bh"], "-1400")
        self.assertIn("BH: - 1.400 ml", etapas.calcular(dados)[0])

    def test_sem_balanco_nao_ha_renal(self):
        dados = copy.deepcopy(DADOS)
        for chave in ("ganhos", "perdas", "conferencia_enfermagem"):
            dados["leitos"][0].pop(chave, None)
        plantao = pronto(dados)
        self.assertEqual(sasi.do_leito(plantao["leitos"][0], plantao["meta"])["evolucao_snapshot"]["renal"], {})


class Janela(unittest.TestCase):
    def test_noturno_sao_as_horas_do_proprio_dia_com_aviso(self):
        arquivo, plantao = do_exemplo(turno="noturno")
        self.assertEqual(arquivo["plantao"]["janela"], "07 - 19 h")
        self.assertEqual(arquivo["evolucao_snapshot"]["turno"], "noturna")
        pas = arquivo["janelas_24h"][0]
        self.assertEqual((pas["janela_inicio"], pas["janela_fim"], pas["n_total"]),
                         ("2026-01-01T07:00:00-03:00", "2026-01-01T19:00:00-03:00", 7))
        self.assertIn(pas["source_text"], etapas.calcular(plantao)[0])
        self.assertTrue(any("janela 07 - 19 h" in a and "decidir no deploy" in a for a in arquivo["warnings"]))

    def test_folha_que_parou_cedo_e_a_janela_real(self):
        dados = copy.deepcopy(DADOS)
        vitais = dados["leitos"][0]["vitais"]
        for nome, serie in vitais.items():
            vitais[nome] = {h: v for h, v in serie.items() if motor._pos(h) <= motor._pos("21")}
        plantao = pronto(dados)
        arquivo = sasi.do_leito(plantao["leitos"][0], plantao["meta"])
        self.assertEqual(arquivo["plantao"]["janela"], "07 - 21 h")
        pas = arquivo["janelas_24h"][0]
        self.assertEqual((pas["janela_inicio"], pas["janela_fim"]),
                         ("2025-12-31T07:00:00-03:00", "2025-12-31T21:00:00-03:00"))

    def test_janela_pedida_a_mao_sai_sem_data(self):
        for meta in ({"recorte": "tarde", "janela": "13 - 19 h"}, {"janela": "12 h"}):
            with self.subTest(meta=meta):
                arquivo, _ = do_exemplo(**meta)
                self.assertTrue(arquivo["janelas_24h"])
                for linha in arquivo["janelas_24h"]:
                    self.assertEqual((linha["janela_inicio"], linha["janela_fim"]), (None, None))
                self.assertTrue(any("pedida à mão" in a for a in arquivo["warnings"]))

    def test_o_turno_do_leito_vale_mais_que_o_da_meta(self):
        dados = copy.deepcopy(DADOS)
        dados["leitos"][0]["turno"] = "noturno"
        plantao = pronto(dados)
        arquivo = sasi.do_leito(plantao["leitos"][0], plantao["meta"])
        self.assertEqual(arquivo["evolucao_snapshot"]["turno"], "noturna")
        self.assertEqual(arquivo["janelas_24h"][0]["janela_fim"], "2026-01-01T19:00:00-03:00")


class ForaDoArquivo(unittest.TestCase):
    def leito(self, **vitais):
        dados = copy.deepcopy(DADOS)
        dados["leitos"][0]["vitais"].update(vitais)
        plantao = pronto(dados)
        return sasi.do_leito(plantao["leitos"][0], plantao["meta"])

    def test_vital_so_com_maximo_e_minimo_fica_de_fora(self):
        arquivo = self.leito(PAM={"max": 90, "min": 60, "flag": 2})
        self.assertNotIn("pam", [l["tipo"] for l in arquivo["janelas_24h"]])
        self.assertNotIn("pam1", arquivo["evolucao_snapshot"]["hemo"])
        self.assertIn("pa_sys_min", arquivo["evolucao_snapshot"]["hemo"])
        self.assertTrue(any(a.startswith("PAM: sem as aferições uma a uma") for a in arquivo["warnings"]))

    def test_limite_da_folha_nao_vira_numero(self):
        arquivo = self.leito(Dx={"07": 212, "11": "< 20", "17": 154})
        dx = arquivo["janelas_24h"][-1]
        self.assertEqual((dx["tipo"], dx["valor_max"], dx["valor_min"], dx["n_total"], dx["n_fora_baixo"]),
                         ("dx", 212, None, 3, 1))
        self.assertTrue(any(a.startswith("Dx: o mínimo na folha é um limite") for a in arquivo["warnings"]))

    def test_unidade_que_o_sasi_nao_tem(self):
        arquivo, _ = do_exemplo(unidade="UTI 9")
        self.assertEqual(arquivo["target"], {"uti": None, "leito": None, "paciente_id": None})
        self.assertTrue(any("não é UTI2, UTI3 nem UTI4" in a for a in arquivo["warnings"]))


class Escrever(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)

    def test_um_arquivo_por_leito_e_tira_o_leito_que_saiu(self):
        destino = self.pasta / "sasi"
        destino.mkdir()
        (destino / "leito-03.json").write_text("{}", encoding="utf-8")
        (destino / "anotacao.txt").write_text("dele", encoding="utf-8")
        escrito = sasi.escrever(pronto(), self.pasta)
        self.assertEqual(sorted(p.name for p in destino.iterdir()), ["anotacao.txt", "leito-99.json"])
        self.assertEqual((escrito["pasta"], escrito["linhas"]), (destino, 8))
        arquivo = json.loads((destino / "leito-99.json").read_text(encoding="utf-8"))
        self.assertEqual(arquivo, sasi.do_leito(pronto()["leitos"][0], pronto()["meta"]))

    def test_plantao_sem_data_ou_turno_que_sirva_nao_escreve_nada(self):
        for meta, frase in (({"data": "01/01"}, "não está como dd/mm/aaaa"), ({"turno": "tarde"}, "não é diurno nem")):
            with self.subTest(meta=meta):
                plantao = pronto()
                plantao["meta"].update(meta)
                with self.assertRaisesRegex(sasi.Erro, frase):
                    sasi.escrever(plantao, self.pasta)
                self.assertFalse((self.pasta / "sasi").exists())


class Comando(unittest.TestCase):
    """`kedro run --pipelines=sasi`, como o operador roda."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name) / "p"

    def test_escreve_os_arquivos_e_diz_que_nao_gravou(self):
        r = kedro(pasta_com(self.pasta), "--pipelines=sasi")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"SASI: 1 leito(s) e 8 linha(s) de sinais vitais em {self.pasta / 'sasi'}. Nada foi gravado no "
                      "Supabase", r.stderr)
        self.assertIn("aviso: L99: SpO2: 1 aferição(ões) ilegível(is) fora da contagem", r.stderr)
        self.assertEqual(sorted(p.name for p in self.pasta.iterdir()), ["plantao.json", "sasi"])
        self.assertEqual([p.name for p in (self.pasta / "sasi").iterdir()], ["leito-99.json"])

    def test_json_fora_do_contrato_nao_escreve(self):
        dados = copy.deepcopy(DADOS)
        del dados["leitos"][0]["ficha"]
        r = kedro(pasta_com(self.pasta, dados), "--pipelines=sasi")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertFalse((self.pasta / "sasi").exists())

    def test_turno_que_o_sasi_nao_tem_para_com_2_e_uma_frase(self):
        dados = copy.deepcopy(DADOS)
        dados["meta"]["turno"] = "tarde"
        r = kedro(pasta_com(self.pasta, dados), "--pipelines=sasi")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("ERRO: o turno do plantão ('tarde') não é diurno nem noturno", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse((self.pasta / "sasi").exists())


class SoArquivo(unittest.TestCase):
    """O SASI é só com pedido dele: o comando é à parte e o módulo não fala com a rede."""

    def test_so_o_comando_sasi_escreve_os_arquivos(self):
        pipelines = pipeline_registry.register_pipelines()
        com_sasi = sorted(nome for nome, p in pipelines.items() if any(n.name == "sasi" for n in p.nodes))
        self.assertEqual(com_sasi, ["sasi"])
        self.assertEqual([n.name for n in pipelines["sasi"].nodes], ["validar", "sasi"])

    def test_o_modulo_nao_importa_nada_de_rede(self):
        fonte = Path(sasi.__file__).read_text(encoding="utf-8")
        importados = set(re.findall(r"^(?:import|from) ([\w.]+)", fonte, re.M))
        self.assertEqual(importados, {"copy", "datetime", "json", "re", "pathlib", "plantao_ao_vivo",
                                      "plantao_ao_vivo.motor"})


if __name__ == "__main__":
    unittest.main()
