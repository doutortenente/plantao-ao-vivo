# -*- coding: utf-8 -*-
"""Formato de entrega pedido em 02/11/2026 (o bloco numa linha só foi desfeito em 29/11/2026: um item por linha), sem "Ingesta hídrica",
séries com "=>", UR e CR seriais na linha dos eletrólitos (eletrólitos sem série) e, na ficha-cola, sem aferição
de glicemia nem escala de correção. Rodar: python3 -m unittest discover -s tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
sys.path.insert(0, str(RAIZ / "skills" / "sasi-ingest-export" / "scripts"))
import build_passagem as motor  # noqa: E402
import estilo as E  # noqa: E402
import ficha_cola  # noqa: E402
import gerar_docx  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))


def paragrafos_da_evolucao(plantao):
    """Os parágrafos do Word da evolução que o gerador faz para o plantão."""
    from docx import Document
    with tempfile.TemporaryDirectory() as tmp:
        caminho = Path(tmp) / "evo.docx"
        gerar_docx.gerar_evolucoes(plantao, caminho)
        return Document(caminho).paragraphs


def formato(p, campo):
    """O que vale para o parágrafo: o que está nele ou, se não estiver, o do estilo dele no modelo."""
    estilo = p.style
    valor = getattr(p.paragraph_format, campo)
    while valor is None and estilo is not None:
        valor, estilo = getattr(estilo.paragraph_format, campo), estilo.base_style
    return valor


def no_xml(p, etiqueta):
    """O elemento do parágrafo ou do estilo dele (e dos estilos de base), ou None."""
    from docx.oxml.ns import qn
    achado, estilo = p._p.find(".//" + qn(etiqueta)), p.style
    while achado is None and estilo is not None:
        achado, estilo = estilo.element.find(".//" + qn(etiqueta)), estilo.base_style
    return achado


PRONTUARIO = {
    "abertura": "Paciente de 60 anos, em 02° dia de internação em UTI por quadro de:",
    "diagnosticos": ["1. \tPneumonia comunitária", "   => CURB-65 2"],
    "antecedentes": ["AP: HAS & DLP.", "Alergias: Nega"],
    "dispositivos": ["CVC - Sim (VJID - 08/01/26)"],
    "uso": ["Drogas Vasoativas: Noradrenalina", "Antibióticos: Sim - Tazocin (DI: 09/01/26 - Atual)"],
    "exames": ["- EcoTT (09/01/26): FEVE < 40%."],
}


class WordDaEvolucao(unittest.TestCase):
    """Pedido de 19/12/2026, cobrado de novo em 23/12/2026: a evolução sai sem traço, sem quebra de página e sem
    recuo. Em 23/12/2026: divisão entre os pacientes, leito e nome como título, para navegar entre eles."""

    @classmethod
    def setUpClass(cls):
        dois = json.loads(json.dumps(EXEMPLO))  # dois leitos: com um só não há o que separar
        dois["leitos"].append(dict(dois["leitos"][0], leito="98", prontuario=PRONTUARIO))
        cls.paragrafos = paragrafos_da_evolucao(dois)
        cls.textos = [p.text for p in cls.paragrafos]
        cls.titulos = [i for i, p in enumerate(cls.paragrafos) if p.style.name == "Heading 1"]

    def test_leito_e_nome_sao_titulo_do_word_um_por_paciente(self):
        self.assertEqual([self.textos[i] for i in self.titulos],
                         ["99 - PACIENTE FICTÍCIO DE EXEMPLO", "98 - PACIENTE FICTÍCIO DE EXEMPLO"])

    def test_a_divisao_entre_pacientes_e_faixa_cinza_no_titulo(self):
        from docx.oxml.ns import qn
        for p in self.paragrafos:
            faixa = no_xml(p, "w:shd")
            cinza = faixa.get(qn("w:fill")) if faixa is not None else None
            self.assertEqual(cinza, E.PAPEL_CINZA_FAIXA if p.style.name == "Heading 1" else None, p.text)

    def test_sem_traco(self):
        self.assertEqual([p.text for p in self.paragrafos if no_xml(p, "w:pBdr") is not None], [])

    def test_sem_quebra_de_pagina_e_um_paragrafo_vazio_entre_os_leitos(self):
        from docx.oxml.ns import qn
        quebras = [p.text for p in self.paragrafos if formato(p, "page_break_before")
                   or any(br.get(qn("w:type")) == "page" for br in p._p.iter(qn("w:br")))]
        self.assertEqual(quebras, [])
        self.assertEqual(self.titulos[0], 0)
        self.assertEqual((self.textos[self.titulos[1] - 1], bool(self.textos[self.titulos[1] - 2])), ("", True))
        self.assertTrue(self.textos[-1])  # nada sobra no fim do documento

    def test_sem_recuo(self):
        com_recuo = [p.text for p in self.paragrafos if formato(p, "left_indent") or formato(p, "first_line_indent")]
        self.assertEqual(com_recuo, [])

    def test_titulo_do_leito_nao_fica_sozinho_no_pe_da_pagina(self):
        for i in self.titulos:  # do título até a 1ª seção, tudo anda junto
            fim = next(n for n in range(i, len(self.paragrafos)) if self.textos[n].endswith(":"))
            self.assertTrue(all(formato(p, "keep_with_next") for p in self.paragrafos[i:fim + 1]), self.textos[i])

    def test_so_times_new_roman_preta(self):
        from docx.oxml.ns import qn
        for p in self.paragrafos:
            fonte = no_xml(p, "w:rFonts")
            self.assertEqual((fonte.get(qn("w:ascii")), fonte.get(qn("w:asciiTheme"))), (E.FONTE, None), p.text)
            self.assertIsNone(no_xml(p, "w:color"), p.text)


class EvolucaoCompleta(unittest.TestCase):
    """23/12/2026: "no gerar evolução vai vir a evolução completa para copiar e colar"."""

    @classmethod
    def setUpClass(cls):
        plantao = json.loads(json.dumps(EXEMPLO))
        plantao["meta"].update(data="10/01/2026", turno="diurno", unidade="UTI 2")
        plantao["leitos"][0].update(admissao_uti="08/01/2026", prontuario=PRONTUARIO)
        plantao["leitos"][0].pop("dia_uti", None)
        cls.paragrafos = paragrafos_da_evolucao(plantao)
        cls.textos = [p.text for p in cls.paragrafos]

    def test_o_prontuario_vem_antes_das_secoes_do_dia_na_ordem_dele(self):
        fim = next(i for i, t in enumerate(self.textos) if t.startswith("Sinais vitais"))
        self.assertEqual(self.textos[:fim], [
            "99 - PACIENTE FICTÍCIO DE EXEMPLO",
            "EVOLUÇÃO DIURNA UTI 2 10/01/26",
            "",
            "Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:",  # admissão 08/01 = 1º dia
            "1. Pneumonia comunitária", "=> CURB-65 2",  # recuo e tabulação da anterior não passam
            "",
            "AP: HAS & DLP.", "Alergias: Nega",
            "",
            "Dispositivos:", "CVC - Sim (VJID - 08/01/26)",
            "",
            "Uso:", "Drogas Vasoativas: Noradrenalina", "Antibióticos: Sim - Tazocin (DI: 09/01/26 - Atual)",
            "",
            "Exames Complementares:", "- EcoTT (09/01/26): FEVE < 40%.",
            ""])

    def test_rotulo_em_negrito_e_valor_normal(self):
        p = next(p for p in self.paragrafos if p.text.startswith("- EcoTT"))
        self.assertEqual([(r.text, bool(r.bold)) for r in p.runs if r.text],
                         [("- EcoTT (09/01/26):", True), (" FEVE < 40%.", False)])

    def test_parte_vazia_do_prontuario_nao_deixa_titulo_solto(self):
        plantao = json.loads(json.dumps(EXEMPLO))
        plantao["leitos"][0]["prontuario"] = dict(PRONTUARIO, exames=[], antecedentes=[])
        textos = [p.text for p in paragrafos_da_evolucao(plantao)]
        self.assertNotIn("Exames Complementares:", textos)
        self.assertNotIn(("", ""), list(zip(textos, textos[1:])))

    def _textos(self, dia_uti=None, **prontuario):
        plantao = json.loads(json.dumps(EXEMPLO))
        plantao["leitos"][0].pop("admissao_uti", None)
        plantao["leitos"][0].update(dia_uti=dia_uti, prontuario=dict(PRONTUARIO, **prontuario))
        return [p.text for p in paragrafos_da_evolucao(plantao)]

    def test_abertura_sai_mesmo_sem_diagnosticos(self):
        self.assertIn(PRONTUARIO["abertura"], self._textos(diagnosticos=[]))

    def test_so_troca_o_dia_da_uti(self):
        for antes, depois in (("1 dia de febre, em 5º dia de UTI:", "1 dia de febre, em 9º dia de UTI:"),
                              ("em 15º dia de internação hospitalar e 5º dia de UTI:",
                               "em 15º dia de internação hospitalar e 9º dia de UTI:"),
                              ("em 5º DIA de internação por:", "em 9º DIA de internação por:"),
                              ("em 5o dia de UTI por:", "em 9º dia de UTI por:"), ("em D5 de UTI por:", "em D9 de UTI por:"),
                              ("com 1 dia de febre:", "com 1 dia de febre:")):
            with self.subTest(antes):
                self.assertIn("Paciente " + depois, self._textos("UTI 2 D9", abertura="Paciente " + antes))

    def test_quebra_de_linha_no_texto_vira_outra_linha(self):
        textos = self._textos(uso=["DVA: Não\nATB: Sim"], antecedentes="AP: HAS")
        self.assertEqual([t for t in textos if t in ("DVA: Não", "ATB: Sim", "AP: HAS")], ["AP: HAS", "DVA: Não", "ATB: Sim"])

    def test_titulo_que_o_leitor_reconhece_amanha(self):
        import evolucao_anterior
        for leito, nome in (("5", "José Silva"), ("05A", "NOME")):
            plantao = json.loads(json.dumps(EXEMPLO))
            plantao["leitos"][0].update(leito=leito, nome=nome)
            lidos = evolucao_anterior.ler([p.text for p in paragrafos_da_evolucao(plantao)])[0]
            self.assertEqual({k: v["nome"] for k, v in lidos.items()}, {{"5": "05"}.get(leito, leito): nome.upper()})

    def test_o_leitor_devolve_o_prontuario_que_o_gerador_escreveu(self):
        import evolucao_anterior
        lido = evolucao_anterior.ler(self.textos)[0]["99"]["prontuario"]
        self.assertEqual(lido, dict(
            PRONTUARIO, abertura="Paciente de 60 anos, em 3º dia de internação em UTI por quadro de:",
            diagnosticos=["1. Pneumonia comunitária", "=> CURB-65 2"]))


class BlocoCompacto(unittest.TestCase):
    def setUp(self):
        self.leito, self.meta = EXEMPLO["leitos"][0], EXEMPLO["meta"]

    def test_um_item_por_linha_sem_ingesta(self):  # 29/11/2026: o Dr. desfez a linha única à mão (L02 e L03)
        txt, _ = motor.render_leito(self.leito, self.meta)
        linhas = txt.split("\n")
        i = next(i for i, l in enumerate(linhas) if l.startswith("Sinais vitais + balanço"))
        bloco = linhas[i + 1:linhas.index("", i)]
        self.assertTrue(bloco[0].startswith("PAS: ") and " | " not in bloco[0], bloco)
        self.assertTrue(bloco[1].startswith("PAD: "), bloco)
        self.assertIn("Dieta: enteral 50 ml/h", bloco)
        self.assertTrue(any(l.startswith("BH: ") for l in bloco), bloco)
        self.assertNotIn("Ingesta", txt)

    def test_diurese_e_debito_na_mesma_linha(self):
        linhas = motor.compactar(["PAS: 120 - 100 mmHg", "Peso: 73 kg | Altura: 156 cm",
                                  "Diurese: 1.200 ml", "Débito urinário: 1,37 ml/kg/h em 12 h", "BH: + 232 ml"])
        self.assertEqual(linhas, ["PAS: 120 - 100 mmHg", "Peso: 73 kg | Altura: 156 cm",
                                  "Diurese: 1.200 ml | Débito urinário: 1,37 ml/kg/h em 12 h", "BH: + 232 ml"])

    def test_motor_guarda_as_linhas_separadas(self):
        r = motor.compute_leito(self.leito, self.meta)  # quem junta é o compactar, na hora de imprimir
        self.assertGreater(len(r["secoes"][0][1]), 5)
        self.assertFalse(any("Ingesta" in l for l in r["secoes"][0][1]))

    def test_ficha_sem_ganhos_no_balanco(self):
        r = motor.compute_leito(self.leito, self.meta)
        _, bal = ficha_cola.celulas_da_grade(r)
        self.assertFalse(any(k == "Ganhos" for k, _ in bal))

    def test_word_da_evolucao_tem_um_paragrafo_por_item(self):
        pars = [p.text for p in paragrafos_da_evolucao(EXEMPLO)]
        i = next(i for i, t in enumerate(pars) if t.startswith("Sinais vitais + balanço"))
        self.assertTrue(pars[i + 1].startswith("PAS: ") and " | " not in pars[i + 1], pars[i + 1])
        self.assertTrue(pars[i + 2].startswith("PAD: "), pars[i + 2])

    def test_bomba_com_seta_nova(self):
        r = motor.compute_leito(self.leito, self.meta)
        nora = [l for l in r["secoes"][0][1] if l.startswith("Noradrenalina")]
        self.assertTrue(nora and "=>" in nora[0] and "->" not in nora[0], nora)

    def test_creatinina_com_as_duas_setas(self):
        import peso
        self.assertEqual(peso.creatinina(["UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 138"]), (1.7, 1.3))
        self.assertEqual(peso.creatinina(["CR: 1,3 -> 1,7 mg/dl"]), (1.7, 1.3))  # evolução antiga


class FichaSemGlicemia(unittest.TestCase):
    def test_tira_aferição_e_correção(self):
        linhas = [["ENDÓCRINO", ["Synthroid (levotiroxina) 50 mcg => 05 · Humalog conforme Dx",
                                 "**G50% 4 amp EV se Dx < 70**"]],
                  ["SN", ["Dextrostix 6/6 h"]],
                  ["CV", ["AAS 100 mg => 13"]]]
        self.assertEqual(ficha_cola.sem_glicemia(linhas), [["ENDÓCRINO", ["Synthroid (levotiroxina) 50 mcg => 05"]],
                                                           ["CV", ["AAS 100 mg => 13"]]])

    def test_insulina_em_horário_fixo_fica(self):
        linhas = [["ENDÓCRINO", ["Lantus (glargina) 10 UI SC => 22", "Insulina regular em BIC 2 UI/h"]]]
        self.assertEqual(ficha_cola.sem_glicemia(linhas), linhas)


if __name__ == "__main__":
    unittest.main()
