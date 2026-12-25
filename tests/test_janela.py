# -*- coding: utf-8 -*-
"""Janela pela hora: o motor confere a janela de 24 h pelas horas das séries (erro de 11/10/2026)."""
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import evolucao as m  # noqa: E402

SLOTS = m.SLOTS


def secao(r, qual):
    """Linhas da seção pelo id ("vitais", "laboratorio"…); [] se ela não saiu."""
    return next((linhas for i, _, linhas in r["secoes"] if i == qual), [])


def titulo(r):
    return next(t for i, t, _ in r["secoes"] if i == "vitais")


def leito(horas, **extra):
    serie = {h: 100 + i for i, h in enumerate(horas)}
    return dict({"leito": "10", "nome": "X", "vitais": {"PAS": serie, "PAM": serie, "FC": serie}}, **extra)


class Janela(unittest.TestCase):
    def test_24h_completa(self):
        r = m.compute_leito(leito(SLOTS), {"janela": "24 h"})
        self.assertEqual(r["janela"], "24 h")
        self.assertEqual(titulo(r), "Sinais vitais + balanço 24 h:")
        self.assertFalse(any("janela" in a for a in r["avisos"]))

    def test_so_noite_caso_11_10(self):
        r = m.compute_leito(leito(SLOTS[6:]), {"janela": "24 h"})
        self.assertEqual(titulo(r), "Sinais vitais + balanço 19 - 05 h:")
        self.assertTrue(any(a.startswith("ALERTA: janela pedida é 24 h") and "faltou o diurno" in a
                            for a in r["avisos"]))

    def test_buraco_vira_aviso(self):
        r = m.compute_leito(leito([h for h in SLOTS if h not in ("11", "13")]), {})
        self.assertEqual(r["janela"], "24 h")
        self.assertTrue(any("faltando às 11 h, 13 h" in a for a in r["avisos"]))

    def test_recorte_pedido_e_respeitado(self):
        r = m.compute_leito(leito(SLOTS[6:]), {"janela": "12 h noturno (19 - 05 h)", "recorte": "noturno"})
        self.assertEqual(r["janela"], "12 h noturno (19 - 05 h)")
        self.assertFalse(any("ALERTA: janela" in a for a in r["avisos"]))

    def test_horas_pares_contam_pela_faixa(self):  # revisão de 21/10: 08-18 h é dia, mesmo fora dos horários
        janela, avisos = m.janela_efetiva(leito(["08", "10", "12", "14", "16", "18", "20", "22", "00", "02", "04",
                                                 "06"]), {"data": "01/01/2026"})
        self.assertEqual((janela, avisos), ("24 h", []))

    def test_24h_escrito_de_outro_jeito_tambem_e_conferido(self):
        for escrito in ("24h", "24 horas", "24 H"):
            janela, avisos = m.janela_efetiva(leito(SLOTS[6:]), {"janela": escrito})
            self.assertEqual(janela, "19 - 05 h", escrito)
            self.assertTrue(any("faltou o diurno" in a for a in avisos), escrito)

    def test_lista_sem_hora_avisa(self):
        r = m.compute_leito({"leito": "1", "nome": "X", "vitais": {"PAS": [120, 110]}}, {})
        self.assertTrue(any("séries sem hora" in a for a in r["avisos"]))

    def test_hora_com_duas_leituras_e_ilegivel(self):
        r = m.compute_leito({"leito": "1", "nome": "X", "vitais": {"PAS": {"07": [140, 132], "09": "?", "19": 90}}}, {})
        self.assertIn("PAS: 140 - 90 mmHg", secao(r, "vitais"))
        self.assertTrue(any("(09 h)" in a for a in r["avisos"]))

    def test_balanco_por_hora_soma_igual(self):
        b = m.calc_balanco([{"nome": "dieta", "serie": {"07": 100, "09": 100}}],
                           [{"nome": "UF", "serie": {f"{h:02d}": (70 if h < 11 else 80) for h in range(7, 19)}}])
        self.assertEqual(b["perda_total"], 920)  # caso real de 11/10: 70 × 4 + 80 × 8


class FichaSegueAJanelaDoMotor(unittest.TestCase):
    # docs/PENDENTE.md §2, conferido em 11/11/2026: o bloco `ficha` dizia "07 - 05 h" (24 h) e a ficha imprimia isso
    # mesmo com o motor rebaixando para "19 - 05 h" por falta do diurno: o erro de 11/10/2026 voltando pela ficha.
    def test_titulo_da_ficha_segue_o_rebaixamento_do_motor(self):
        import json
        import tempfile
        sys.path.insert(0, str(RAIZ / "gerador"))
        import ficha_cola
        from docx import Document
        from docx.oxml.ns import qn
        dados = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        l = dados["leitos"][0]
        series = list(l["vitais"].values()) + [it.get("serie") for it in l["ganhos"] + l["perdas"]]
        for serie in series:  # tira o diurno da folha inteira (vitais e balanço): só sobra 19 a 05 h
            if isinstance(serie, dict):
                for h in [h for h in serie if 7 <= int(h) <= 18]:
                    del serie[h]
        self.assertIn("07 - 05 h", l["ficha"]["janela_controles"])  # o bloco continua dizendo 24 h
        with tempfile.TemporaryDirectory() as tmp:
            cola = Path(tmp) / "cola.docx"
            ficha_cola.gerar(dados, cola, {})
            texto = "".join(t.text or "" for t in Document(str(cola)).element.body.iter(qn("w:t")))
        self.assertIn("19 - 05 h", texto)
        self.assertNotIn("07 - 05 h", texto)


class JanelaReal(unittest.TestCase):
    """28/11/2026: folha escaneada às 23 h, preenchida só até 19 - 21 h. O motor chamava de "24 h" (tinha o 19, que
    conta como noite) e o débito saía em 24 h. Agora o título é a janela real que a folha cobre e as horas do balanço
    saem das células."""

    def test_folha_so_ate_19h(self):
        janela, avisos = m.janela_efetiva(leito(SLOTS[:7]), {"janela": "24 h"})
        self.assertEqual(janela, "07 - 19 h")
        self.assertFalse(any(a.startswith("ALERTA") for a in avisos), avisos)
        self.assertTrue(any("janela real 07 - 19 h" in a for a in avisos), avisos)

    def test_folha_ate_21h(self):
        self.assertEqual(m.janela_efetiva(leito(SLOTS[:8]), {})[0], "07 - 21 h")

    def test_comeco_faltando_continua_alerta(self):
        janela, avisos = m.janela_efetiva(leito(SLOTS[2:]), {})
        self.assertEqual(janela, "11 - 05 h")
        self.assertTrue(any(a.startswith("ALERTA") and "diurno" in a for a in avisos), avisos)

    def test_balanco_parcial_tem_janela_e_horas_proprias(self):
        l = leito(SLOTS[:8], ganhos=[{"nome": "dieta SNE", "serie": {f"{h:02d}": 40 for h in range(7, 19)}}],
                  perdas=[{"nome": "diurese (SVD)", "serie": {"09": 300, "15": 300}}],
                  peso_kg=50)
        r = m.compute_leito(l, {"data": "28/11/2026", "janela": "24 h"})
        self.assertEqual(r["janela"], "07 - 21 h")
        self.assertEqual(r["janela_balanco"], "07 - 19 h")
        self.assertIn("Débito urinário: 1,00 ml/kg/h em 12 h", secao(r, "vitais"))  # 600 ml / 12 h / 50 kg

    def test_24h_completa_nao_muda(self):
        r = m.compute_leito(leito(SLOTS), {"janela": "24 h"})
        self.assertEqual((r["janela"], r["janela_balanco"]), ("24 h", "24 h"))
        self.assertEqual(titulo(r), "Sinais vitais + balanço 24 h:")

    def test_titulo_separa_vitais_e_balanco_quando_diferem(self):
        l = leito(SLOTS[:8], ganhos=[{"nome": "dieta SNE", "serie": {f"{h:02d}": 40 for h in range(7, 19)}}])
        r = m.compute_leito(l, {"janela": "24 h"})
        self.assertEqual(titulo(r), "Sinais vitais 07 - 21 h + balanço 07 - 19 h:")

    def test_sem_folha_de_vitais_titulo_so_do_balanco(self):
        # 05/12/2026 L02: só veio a página do balanço; o título dizia "Sinais vitais 24 h" sem vital nenhum
        l = {"leito": "02", "nome": "X",
             "ganhos": [{"nome": "dieta SNE", "serie": {f"{h:02d}": 55 for h in range(7, 23)}}],
             "perdas": [{"nome": "diurese", "serie": {"10": 500, "22": 500}}]}
        r = m.compute_leito(l, {"janela": "24 h"})
        self.assertEqual(titulo(r), "Balanço 07 - 23 h:")

    def test_ficha_usa_a_janela_real_do_balanco(self):
        sys.path.insert(0, str(RAIZ / "gerador"))
        import ficha_cola
        l = dict(leito(SLOTS[:8]), ficha={})
        self.assertEqual(ficha_cola.janelas(l, {"janela": "24 h", "data": "28/11/2026"}, "07 - 21 h", "07 - 19 h"),
                         ("07 - 21 h", "07 - 19 h"))

    def test_ficha_sem_folha_de_vitais_nao_diz_07_05(self):
        # 05/12/2026 L02: só a página do balanço; CONTROLES saía "05/12 · 07 - 05 h" com a grade vazia
        sys.path.insert(0, str(RAIZ / "gerador"))
        import ficha_cola
        l = {"leito": "02", "nome": "X", "ficha": {},
             "perdas": [{"nome": "diurese", "serie": {"10": 500, "22": 500}}]}
        self.assertEqual(ficha_cola.janelas(l, {"janela": "24 h", "data": "05/12/2026"}, "24 h", "07 - 23 h"),
                         ("05/12", "07 - 23 h"))


    def test_ficha_sem_vitais_ignora_a_janela_copiada_do_exemplo(self):  # revisão 20/12/2026
        sys.path.insert(0, str(RAIZ / "gerador"))
        import ficha_cola
        l = {"leito": "02", "nome": "X", "ficha": {"janela_controles": "05/12  ·  07 - 05 h"},
             "perdas": [{"nome": "diurese", "serie": {"10": 500, "04": 500}}]}
        self.assertEqual(ficha_cola.janelas(l, {"janela": "24 h", "data": "05/12/2026"}, "24 h", "24 h")[0],
                         "05/12")

if __name__ == "__main__":
    unittest.main()
