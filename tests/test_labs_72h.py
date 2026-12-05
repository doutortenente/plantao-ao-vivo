# -*- coding: utf-8 -*-
"""Laboratório seriado de 72 h da ficha-cola (22/11/2026). Rodar: python3 -m unittest discover -s tests"""
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import labs_72h as L  # noqa: E402


def laudo(coleta, **valores):
    nomes = {"HB": "HEMOGLOBINA", "PLAQ": "PLAQUETAS", "UR": "UREIA", "CR": "CREATININA", "NA": "SODIO",
             "K": "POTASSIO", "CA": "CALCIO", "CAI": "CALCIO IONICO"}
    linhas = [f"               {nomes[k]}                          {v} mg/dL" for k, v in valores.items()]
    return "\n".join(linhas + [f"               Data da Coleta: {coleta}          Resultado liberado em: {coleta}"])


class Serie72h(unittest.TestCase):
    def setUp(self):
        # largura fixa por caractere: o teste não depende da fonte instalada (o CI pode não ter a Liberation)
        self._larg = L.largura_cm
        L.largura_cm = lambda txt, pt=10: len(txt) * 0.14
        self.addCleanup(setattr, L, "largura_cm", self._larg)
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        arquivos = {
            "03-teste-labs-19-11-26.txt": laudo("19/11/2026 00:05:00", HB="10,10", UR="120,0"),
            "03-teste-labs-20-11-26.txt": laudo("20/11/2026 00:05:00", HB="9,60", PLAQ="248.000", UR="135,3",
                                               CR="1,2", NA="163,2"),
            "03-teste-labs-21-11-26.txt": laudo("21/11/2026 00:05:00", HB="7,80", PLAQ="237.000", UR="133,9",
                                               CR="1,4", NA="163,0"),
            "03-teste-labs-22-11-26.txt": laudo("22/11/2026 00:03:00", HB="8,30", PLAQ="247.000", UR="143,1",
                                               CR="1,1"),
            "03-teste-gaso-22-11-26.txt": laudo("22/11/2026 05:00:00", HB="6,1", NA="150"),
            "07-teste-labs-21-11-26.txt": laudo("21/11/2026 10:27:00", CA="8,8", CAI="0,96"),
            "07-teste-labs2-21-11-26.txt": laudo("21/11/2026 18:52:00", CA="8,9", CAI="0,98"),
        }
        for nome, txt in arquivos.items():
            (d / nome).write_text(txt, encoding="utf-8")
        self.por_leito, self.avisos = L.ler(sorted(d.iterdir()))

    def tearDown(self):
        self.tmp.cleanup()

    def test_tres_dias_ate_a_ultima_coleta(self):
        b = L.bloco(self.por_leito["03"], ate=date(2026, 11, 22))
        self.assertEqual(b["lab_titulo"], "LABORATÓRIO 20/11 => 21/11 => 22/11")
        self.assertIn("Hb 9,6 => 7,8 => 8,3 | Plaq 248 => 237 => 247 mil", b["lab"])
        self.assertIn("Ur 135,3 => 133,9 => 143,1 | Cr 1,2 => 1,4 => 1,1", b["lab"])

    def test_gasometria_nao_da_hb_nem_na(self):  # 05/12/2026: da gaso, só os 7 da linha Gaso do BRIEFING
        b = L.bloco(self.por_leito["03"], ate=date(2026, 11, 22))
        self.assertFalse(any("6,1" in l for l in b["lab"]), b["lab"])  # Hb da gaso não substitui a do hemograma
        self.assertTrue(any(l.startswith("Na 163,2 => 163 => —") for l in b["lab"]), b["lab"])  # Na só na gaso: —

    def test_dia_sem_coleta_na_janela_aparece_no_titulo(self):
        b = L.bloco(self.por_leito["07"], ate=date(2026, 11, 22))
        self.assertEqual(b["lab_titulo"], "LABORATÓRIO 21/11 (22/11 sem coleta)")
        self.assertIn("Ca 8,9 | CaI 0,98", b["lab"])  # vale a última coleta do dia

    def test_por_coleta_mostra_as_horas(self):
        b = L.bloco(self.por_leito["07"], por_coleta=True, ate=date(2026, 11, 22))
        self.assertEqual(b["lab"][0], "Coletas 21/11 10 h · 21/11 18 h")
        self.assertIn("Ca 8,8 => 8,9 | CaI 0,96 => 0,98", b["lab"])

    def test_buraco_mantem_a_serie_alinhada_com_as_datas(self):
        self.assertEqual(L.serie([(1, {}), (2, {"P": "5,6"}), (3, {"P": "5,2"})], "P"), "— => 5,6 => 5,2")

    def test_numeros(self):
        self.assertEqual(L._valor("HB", "9,00"), "9,0")
        self.assertEqual(L._valor("NA", "138,0"), "138")
        self.assertEqual(L._valor("pH", "7,297"), "7,30")
        self.assertEqual(L._valor("PLAQ", "205.000"), "205")
        self.assertEqual(L._valor("CAI", "1,00"), "1,00")


class ValoresDoNavegador(unittest.TestCase):
    """--valores: o JSON do painel da skill exames-navegador (PlantaoExames.json()), sem PDF (29/11/2026)."""

    def setUp(self):
        self._larg = L.largura_cm
        L.largura_cm = lambda txt, pt=10: len(txt) * 0.14
        self.addCleanup(setattr, L, "largura_cm", self._larg)
        v = lambda dia, hora, sigla, valor, grupo: [f"2030-01-{dia}T{hora}:00.000Z", sigla, valor, grupo]  # hora UTC
        self.dados = {"referencia": "2030-01-10T15:00:00.000Z", "pacientes": [{
            "leito": "09", "nome": "PACIENTE FICTICIO DA SILVA", "laboratorio": [], "avisos": [], "valores": [
                v("08", "03:00", "HB", "9,60", "HEMOGRAMA"), v("08", "03:00", "PLAQ", "248.000", "HEMOGRAMA"),
                v("08", "03:00", "UR", "135,3", "UREIA"), v("08", "03:00", "CR", "1,2", "CREATININA"),
                v("09", "03:00", "HB", "7,80", "HEMOGRAMA"), v("09", "03:00", "PLAQ", "237.000", "HEMOGRAMA"),
                v("09", "03:00", "UR", "133,9", "UREIA"), v("09", "03:00", "CR", "1,4", "CREATININA"),
                v("10", "03:20", "HB", "8,30", "HEMOGRAMA"), v("10", "03:20", "PLAQ", "247.000", "HEMOGRAMA"),
                v("10", "03:20", "UR", "143,1", "UREIA"), v("10", "03:20", "CR", "1,1", "CREATININA"),
                v("10", "03:20", "NA", "139,0", "SÓDIO"), v("10", "08:00", "NA", "150", "GASOMETRIA STAT"),
                v("10", "03:20", "CA", "8,9", "CÁLCIO"), v("10", "08:00", "pH", "7,297", "GASOMETRIA STAT"),
            ]}]}

    def test_serie_de_72h_igual_a_dos_laudos(self):
        por_leito, avisos = L.ler_valores(self.dados)
        self.assertEqual(avisos, [])
        b = L.bloco(por_leito["09"], ate=date(2030, 1, 10))
        self.assertEqual(b["lab_titulo"], "LABORATÓRIO 08/01 => 09/01 => 10/01")
        self.assertIn("Hb 9,6 => 7,8 => 8,3 | Plaq 248 => 237 => 247 mil", b["lab"])
        self.assertIn("Ur 135,3 => 133,9 => 143,1 | Cr 1,2 => 1,4 => 1,1", b["lab"])
        self.assertTrue(any(l.startswith("pH — => — => 7,30") for l in b["lab"]), b["lab"])

    def test_gasometria_nao_vence_o_laboratorio_central_no_mesmo_dia(self):
        b = L.bloco(L.ler_valores(self.dados)[0]["09"], ate=date(2030, 1, 10))
        self.assertTrue(any(l.startswith("Na — => — => 139") for l in b["lab"]), b["lab"])

    def test_na_so_da_gasometria_nao_entra(self):
        self.dados["pacientes"][0]["valores"] = [x for x in self.dados["pacientes"][0]["valores"] if x[3] != "SÓDIO"]
        b = L.bloco(L.ler_valores(self.dados)[0]["09"], ate=date(2030, 1, 10))
        self.assertFalse(any(l.startswith("Na") for l in b["lab"]), b["lab"])

    def test_coleta_vira_dia_de_brasilia(self):
        self.dados["pacientes"][0]["valores"] = [["2030-01-10T02:30:00.000Z", "K", "4,1", "POTASSIO"]]  # 09/01 23:30
        (quando, valores, _), = L.ler_valores(self.dados)[0]["09"]
        self.assertEqual((quando.day, quando.hour, valores), (9, 23, {"K": "4,1"}))

    def test_navegador_manda_so_as_siglas_da_serie(self):  # n8n/exames/navegador.js, SIGLAS_72H = ORDEM daqui
        js = (RAIZ / "n8n" / "exames" / "navegador.js").read_text(encoding="utf-8")
        siglas = set(re.findall(r"'([^']+)'", re.search(r"SIGLAS_72H = new Set\(\[([^\]]*)\]\)", js).group(1)))
        self.assertEqual(siglas, {s for s, _ in L.ORDEM})

    def test_paciente_sem_leito_e_linha_quebrada_viram_aviso(self):
        self.dados["pacientes"].append({"leito": "", "nome": "SEM LEITO", "valores": [["2030-01-10T03:00:00.000Z", "K", "4", "K"]]})
        self.dados["pacientes"][0]["valores"].append(["ontem", "K", "4,0", "POTASSIO"])
        por_leito, avisos = L.ler_valores(self.dados)
        self.assertEqual(list(por_leito), ["09"])
        self.assertEqual(len(avisos), 2, avisos)


if __name__ == "__main__":
    unittest.main()


class Largura(unittest.TestCase):
    def test_medida_proxima_da_times(self):  # com a fonte ou na estimativa, "Hb … | Plaq …" cabe na coluna
        self.assertLess(L.largura_cm("Hb 9,6 => 7,8 => 8,3   |   Plaq 248 => 237 => 247 mil"), L.LARGURA_CM)
