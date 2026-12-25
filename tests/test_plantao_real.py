# -*- coding: utf-8 -*-
"""O leitor, os blocos fixos e a gramática contra as evoluções reais dele, que ficam fora do repositório.
A pasta é a de um plantão, na árvore do OneDrive (`<plantão>/inputs`, `<plantão>/outputs`):
    PLANTAO_REAL=<pasta> python3 -m unittest tests.test_plantao_real -v
Sem a variável, a classe PlantaoReal é pulada; Conferencia roda sempre, sobre o texto de referência do exemplo."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import conferir_real as CR  # noqa: E402

# o texto de referência um ano depois: do dia 20/12/2026 em diante, a forma é cobrada
GOLDEN = (RAIZ / "tests" / "golden" / "evolucao-exemplo.txt").read_text(encoding="utf-8").replace(
    "/26", "/27").replace("/25", "/26")
ADMISSAO = RAIZ / "tests" / "fixtures" / "admissao-ficticia.txt"
PASTA = os.environ.get("PLANTAO_REAL")


def rodar(*args):
    """(código de saída, o que saiu na tela)."""
    tela = io.StringIO()
    with contextlib.redirect_stdout(tela):
        codigo = CR.main([str(a) for a in args])
    return codigo, tela.getvalue()


class Conferencia(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)

    def conferir(self, texto, nome="evolucoes.txt"):
        (self.pasta / nome).parent.mkdir(parents=True, exist_ok=True)
        (self.pasta / nome).write_text(texto, encoding="utf-8")
        leitos, _ = CR.conferir(self.pasta)
        return leitos

    def linha(self, texto, trecho):
        return next(i for i, x in enumerate(texto.splitlines(), start=1) if trecho in x)

    def test_o_texto_de_referencia_volta_igual(self):
        [r] = self.conferir(GOLDEN)
        self.assertEqual((r.leito, r.documento, f"{r.data:%d/%m/%y}", r.exigido), ("99", "evolução", "01/01/27", True))
        self.assertEqual([(b.nome, b.iguais, b.total) for b in r.blocos], [
            ("cabeçalho", 2, 2), ("abertura", 5, 5), ("antecedentes", 5, 5), ("dispositivos", 5, 5), ("uso", 5, 5),
            ("exames complementares", 1, 1)])
        self.assertEqual((r.perdidas, r.recusadas, r.listadas, r.contrato, r.fixos_iguais), ([], [], [], [], True))
        self.assertEqual(rodar(self.pasta)[0], 0)

    def test_o_que_o_motor_escreve_de_outro_jeito_sai_listado_com_o_motivo(self):
        texto = GOLDEN
        for dele, do_motor in (("DIURNA 01/01/27 - UTI 2", "DIURNA UTI 2 01/01/27"), ("em 03° dia", "em 3º dia"),
                               ("2.\tLRA", "2. LRA"), ("IOT - Não .", "IOT - Não."), ("SVD - Sim (30/12/26).",
                               "SVD - Sim (30/12/26)"), ("(DI: 30/12/26 - Atual)\nNPT: Não  .",
                               "(D2, I: 30/12/26 - Atual)\nNPT: Não."), ("TNE: Sim", "TNE: Sim.")):
            texto = texto.replace(do_motor, dele)
        [r] = self.conferir(texto)
        n = {x: self.linha(texto, x)
             for x in ("01/01/27 -", "03°", "LRA KDIGO I", "IOT", "SVD", "Antibi", "NPT", "TNE")}
        self.assertEqual({b.nome: [(x, motivos) for x, _, motivos in b.refeitas] for b in r.blocos if b.refeitas}, {
            "cabeçalho": [(n["01/01/27 -"], ["ordem do título"])],
            "abertura": [(n["03°"], ["dia de UTI"]), (n["LRA KDIGO I"], ["espaço"])],
            "dispositivos": [(n["IOT"], ["espaço"]), (n["SVD"], ["ponto final"])],
            "uso": [(n["Antibi"], ["D do antibiótico"]), (n["NPT"], ["espaço"]), (n["TNE"], ["ponto final"])]})
        self.assertTrue(r.fixos_iguais)
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 0)
        self.assertIn(f"uso: 2 de 5 idênticas, 3 em outra forma: {n['Antibi']} (D do antibiótico), "
                      f"{n['NPT']} (espaço), {n['TNE']} (ponto final)", tela)

    def test_titulo_com_texto_a_mais_e_diferente(self):
        for titulo in ("EVOLUÇÃO DIURNA UTI 2 01/01/27 REVISADA", "EVOLUÇÃO DIURNA 01/01/27 - UTI 2 (2)",
                       "EVOLUÇÃO MÉDICA DIURNA UTI 2 01/01/27"):
            with self.subTest(titulo):
                texto = GOLDEN.replace("EVOLUÇÃO DIURNA UTI 2 01/01/27", titulo)
                [r] = self.conferir(texto)
                self.assertEqual([(b.nome, [x for x, _ in b.diferentes]) for b in r.blocos if not b.igual],
                                 [("cabeçalho", [2])])
                self.assertEqual((r.exigido, rodar(self.pasta)[0]), (True, 1))

    def test_espaco_e_ponto_a_mais_no_titulo_saem_listados(self):
        for titulo, motivos in (("EVOLUÇÃO DIURNA  UTI 2 01/01/27", ["espaço"]),
                                ("EVOLUÇÃO DIURNA UTI 2 01/01/27.", ["ponto final"]),
                                ("EVOLUÇÃO DIURNA -  01/01/27 - UTI 2", ["espaço", "ordem do título"])):
            with self.subTest(titulo):
                [r] = self.conferir(GOLDEN.replace("EVOLUÇÃO DIURNA UTI 2 01/01/27", titulo))
                self.assertEqual([m for _, _, m in r.blocos[0].refeitas], [motivos])

    def test_d_do_antibiotico_que_a_origem_traz_e_conferido(self):
        texto = GOLDEN.replace("(D2, I: 30/12/26 - Atual)\nNPT", "(D9, I: 30/12/26 - Atual)\nNPT")
        [r] = self.conferir(texto)
        self.assertEqual([(b.nome, [x for x, _ in b.diferentes], len(b.sobras)) for b in r.blocos if not b.igual],
                         [("uso", [self.linha(texto, "Antibióticos:")], 1)])
        self.assertEqual((r.fixos_iguais, r.perdidas), (False, []))
        self.assertEqual(rodar(self.pasta)[0], 1)

    def test_leito_sem_bloco_reconhecido_reprova(self):
        texto = GOLDEN + "\n98 - X\nlinha solta\noutra linha solta\n"
        r, vazio = self.conferir(texto)
        n = self.linha(texto, "98 - X")
        self.assertEqual((r.perdidas, vazio.leito, [x for x, _ in vazio.perdidas]), ([], "98", [n + 1, n + 2]))
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertIn(f"linhas sem destino: linhas {n + 1}, {n + 2}", tela)

    def test_leito_repetido_e_conferido_nas_duas_vezes(self):
        texto = GOLDEN.replace("Drogas Vasoativas: Nora", "Drogas Vasoativas: 2 Nora") + "\n" + GOLDEN
        self.assertEqual([(r.leito, r.fixos_iguais) for r in self.conferir(texto)], [("99", False), ("99", True)])

    def test_documento_exigido_sem_bloco_fixo_reprova(self):
        paciente, resto = GOLDEN.split("\n", 1)
        dia = "Sinais vitais + " + GOLDEN.split("Sinais vitais + ")[1]
        [r] = self.conferir(f"{paciente}\n{resto.splitlines()[0]}\n\n{dia}")
        self.assertEqual((r.exigido, r.blocos[0].nome, r.blocos[0].iguais, r.fixos_iguais),
                         (True, "cabeçalho", 2, False))
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertIn("nenhum bloco fixo reconhecido", tela)

    def test_linha_que_volta_diferente_da_o_numero_e_o_codigo_1(self):
        texto = GOLDEN.replace("Drogas Vasoativas: Noradrenalina", "Drogas Vasoativas: Noradrenalina 0,05 mcg/kg/min")
        [r] = self.conferir(texto)
        n = self.linha(texto, "Drogas Vasoativas")
        self.assertEqual([(b.nome, [x for x, _ in b.diferentes]) for b in r.blocos if b.diferentes], [("uso", [n])])
        self.assertEqual(r.perdidas, [])  # o aviso do leitor cita a linha
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertRegex(tela, rf"uso: 4 de 5 idênticas; diferente: linha {n}\b")

    def test_documento_de_antes_de_20_12_2026_so_lista(self):
        texto = GOLDEN.replace("UTI 2 01/01/27", "UTI 2 19/12/26").replace("Vasoativas: Nora", "Vasoativas: 2 Nora")
        [r] = self.conferir(texto)
        self.assertEqual((r.exigido, r.fixos_iguais), (False, False))
        self.assertEqual(rodar(self.pasta)[0], 0)

    def test_linha_que_o_leitor_perde_aparece(self):
        ler = CR.evolucao_anterior.ler

        def perde(*args):
            leitos, avisos = ler(*args)
            leitos["99"]["exame_fisico"].pop(2)
            leitos["99"]["historia"].pop()
            return leitos, avisos
        with mock.patch.object(CR.evolucao_anterior, "ler", perde):
            [r] = self.conferir(GOLDEN)
            self.assertEqual([n for n, _ in r.perdidas],
                             [self.linha(GOLDEN, "HMA:"), self.linha(GOLDEN, "- Sistema CardioVascular")])
            self.assertEqual(rodar(self.pasta)[0], 1)

    def test_cabecalho_do_word_antigo_tem_destino(self):  # "LEITO 99 NOME" e a linha com idade, dia, turno e data
        dia = GOLDEN.split("Sinais vitais + ")[1]
        antigo = "60M  ·  D3 UTI  ·  Evolução diurna UTI 2  ·  19/12/2026"
        [r] = self.conferir(f"LEITO 99  PACIENTE FICTÍCIO DE EXEMPLO\n{antigo}\nSinais vitais + {dia}")
        self.assertEqual((r.blocos, r.perdidas, r.contrato), ([], [], []))
        [r] = self.conferir(f"LEITO 99  PACIENTE FICTÍCIO DE EXEMPLO\n{antigo}\nLinha solta\nSinais vitais + {dia}")
        self.assertEqual(r.perdidas, [])  # o aviso do leitor cita a linha solta

    def test_texto_livre_em_outra_forma_e_listado_sem_mudar_o_codigo(self):
        texto = GOLDEN.replace("- Sistema Digestório:", "- TGI:").replace("Exame físico:", "Exame Físico Geral:")
        [r] = self.conferir(texto)
        titulo, tgi = self.linha(texto, "Exame Físico Geral:"), self.linha(texto, "- TGI:")
        self.assertEqual([(s, m, n) for s, m, n, _ in r.listadas],
                         [("exame físico", ["título do exame físico"], titulo),
                          ("exame físico", ["rótulo do exame físico"], tgi)])
        self.assertEqual(r.recusadas, [])
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 0)
        self.assertIn(f"exame físico, em outra forma: {titulo} (título do exame físico), {tgi} (rótulo do exame físico)",
                      tela)

    def test_linha_do_motor_que_a_gramatica_recusa_reprova_de_20_12_em_diante(self):
        for dele, do_motor, secao in (("mg/dl | NA: 138", "mg/dl\nNA: 138", "laboratório"),
                                      ("Peso: 70 kg\nDieta: enteral", "Dieta: enteral", "sinais vitais e balanço")):
            with self.subTest(secao):
                texto = GOLDEN.replace(do_motor, dele)
                [r] = self.conferir(texto)
                self.assertEqual([s for s, _, _, _ in r.recusadas], [secao])
                self.assertEqual(rodar(self.pasta)[0], 1)
                [r] = self.conferir(texto.replace("UTI 2 01/01/27", "UTI 2 19/12/26"))
                self.assertEqual([s for s, _, _, _ in r.recusadas], [secao])
                self.assertEqual(rodar(self.pasta)[0], 0)

    def test_erro_de_contrato_reprova_de_20_12_em_diante(self):
        texto = GOLDEN.replace("Dispositivos:\nIOT - Não.\n", "Dispositivos:\nIOT - Sim (35/13/26)\n")
        [r] = self.conferir(texto)
        self.assertEqual(len(r.contrato), 1, r.contrato)
        self.assertIn("dispositivos", r.contrato[0])
        self.assertEqual((r.fixos_iguais, r.perdidas, rodar(self.pasta)[0]), (True, [], 1))
        [r] = self.conferir(texto.replace("UTI 2 01/01/27", "UTI 2 19/12/26"))
        self.assertEqual((len(r.contrato), rodar(self.pasta)[0]), (1, 0))

    def test_documento_sem_data_no_titulo_usa_a_do_nome(self):
        texto = GOLDEN.replace("DIURNA UTI 2 01/01/27", "DIURNA UTI 2").replace("(D2, I: 30/12/26 - Atual)\nNPT",
                                                                              "(I: 30/12/26 - Atual)\nNPT")
        abertura = self.linha(texto, "Paciente de")  # sem data nenhuma, o "3º dia" não vira data de admissão
        for nome, data, exigido in (("19-12-26-uti2/evolucoes.txt", "19/12/26", False),
                                    ("19-12-26-uti2/outputs/20-12-26-evolucoes.txt", "20/12/26", True),
                                    ("20-12-26-uti2/19-12-26-uti2/inputs/evolucoes.txt", "19/12/26", False),
                                    ("35-13-26-uti2/evolucoes.txt", None, True), ("evolucoes.txt", None, True)):
            with self.subTest(nome):
                [r] = self.conferir(texto, nome)
                self.assertEqual((r.data and f"{r.data:%d/%m/%y}", r.exigido, [n for n, _ in r.perdidas]),
                                 (data, exigido, [] if data else [abertura]))
                self.assertEqual([b.nome for b in r.blocos if not b.igual],
                                 ["cabeçalho"] if data else ["cabeçalho", "abertura"])
                self.assertEqual(rodar(self.pasta)[0], 1 if exigido else 0)
                (self.pasta / nome).unlink()

    def test_admissao_sem_data_no_titulo_usa_a_do_nome(self):
        linhas = ADMISSAO.read_text(encoding="utf-8").replace("/26", "/27").replace("/25", "/26").splitlines()
        linhas[1] = "ADMISSÃO UTI 2"
        [r] = self.conferir("\n".join(linhas), "01-01-27-x/admissao.txt")
        self.assertEqual((r.documento, f"{r.data:%d/%m/%y}", r.exigido), ("admissão", "01/01/27", True))
        self.assertEqual({b.nome: [n for n, _ in b.diferentes] for b in r.blocos if not b.igual}, {})
        self.assertEqual((r.perdidas, r.contrato, rodar(self.pasta)[0]), ([], [], 0))

    def test_a_data_do_titulo_vale_sobre_a_do_nome(self):
        [r] = self.conferir(GOLDEN, "19-12-26-uti2/19-12-26-evolucoes.txt")
        self.assertEqual((f"{r.data:%d/%m/%y}", r.exigido), ("01/01/27", True))

    def test_o_fim_da_saida_traz_o_resumo_por_arquivo_e_o_total(self):
        do_dia = sum(1 for x in GOLDEN.split("Exames Complementares:")[1].splitlines()[3:] if x)
        outra = GOLDEN.replace("IOT - Não.", "IOT - Não").replace("2.\tLRA", "2. LRA").replace(
            "SVD - Sim (30/12/26)", "SVD - Sim  (30/12/26).").replace("Vasoativas: Nora", "Vasoativas: 2 Nora").replace(
            "- Sistema Digestório:", "- TGI:").replace("mg/dl\nNA: 138", "mg/dl | NA: 138")
        self.conferir(GOLDEN, "a.txt")
        self.conferir(outra, "b.txt")
        esperado = f"""Resumo
  a.txt
    blocos fixos: 23 idênticas, 0 em outra forma, 0 diferentes, 0 sem destino
    blocos do dia: {do_dia} na gramática, 0 recusadas, 0 listadas
  b.txt
    blocos fixos: 20 idênticas, 2 em outra forma (espaço + ponto final 1, ponto final 1), 1 diferentes, 0 sem destino
    blocos do dia: {do_dia - 3} na gramática, 1 recusadas, 1 listadas (rótulo do exame físico 1)
  total
    blocos fixos: 43 idênticas, 2 em outra forma (espaço + ponto final 1, ponto final 1), 1 diferentes, 0 sem destino
    blocos do dia: {2 * do_dia - 3} na gramática, 1 recusadas, 1 listadas (rótulo do exame físico 1)
"""
        tela = rodar(self.pasta)[1]
        self.assertEqual(tela[tela.index("Resumo\n"):].rsplit("\n", 2)[0] + "\n", esperado)

    def test_evolucao_seguinte_so_lista_o_que_ele_editou(self):
        seguinte = GOLDEN.replace("UTI 2 01/01/27", "UTI 2 02/01/27").replace("em 3º dia", "em 4º dia").replace(
            "(D2, I: 30/12/26 - Atual)\nNPT", "(D3, I: 30/12/26 - Atual)\nNPT")
        seguinte = seguinte.replace("CVC - Sim (VJID", "CVC - Sim (VJIE")
        self.conferir(GOLDEN, "a.txt")
        (self.pasta / "outputs").mkdir()
        (self.pasta / "outputs" / "b.txt").write_text(seguinte, encoding="utf-8")
        _, pares = CR.conferir(self.pasta)
        [par] = pares
        n = self.linha(seguinte, "CVC - Sim")
        self.assertEqual((par.leito, par.anterior.arquivo, par.seguinte.arquivo), ("99", "a.txt", "outputs/b.txt"))
        self.assertEqual({b: (saiu, entrou) for b, _, saiu, entrou in par.blocos if saiu or entrou},
                         {"dispositivos": ([n], [n])})
        self.assertEqual(rodar(self.pasta)[0], 0)  # edição dele: lista, não falha

    def test_a_tela_sai_sem_o_texto_do_paciente(self):
        self.conferir(GOLDEN.replace("Drogas Vasoativas: Noradrenalina", "Drogas Vasoativas: 2 Noradrenalina"))
        self.assertNotIn("Noradrenalina", rodar(self.pasta)[1])
        self.assertIn("Drogas Vasoativas: 2 Noradrenalina", rodar(self.pasta, "--texto")[1])

    def test_pasta_sem_evolucao_e_arquivo_que_nao_e_evolucao(self):
        self.assertEqual(rodar(self.pasta)[0], 1)
        (self.pasta / "labs.txt").write_text("HB 10\n", encoding="utf-8")
        self.conferir(GOLDEN)
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 0)
        self.assertIn("labs.txt: sem leito de evolução ou admissão", tela)
        (self.pasta / "evolucao-2.txt").write_text("texto sem leito\n", encoding="utf-8")
        self.assertEqual(rodar(self.pasta)[0], 1)  # o nome diz evolução e nada foi lido


@unittest.skipUnless(PASTA, "sem dado real: rode com PLANTAO_REAL=<pasta do plantão> "
                            "python3 -m unittest tests.test_plantao_real -v")
class PlantaoReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.leitos, _ = CR.conferir(PASTA)

    def cada(self, so_exigidos=False):
        leitos = [r for r in self.leitos if r.exigido or not so_exigidos]
        self.assertTrue(leitos, "nenhuma evolução lida")
        return [(r, self.subTest(arquivo=r.arquivo, leito=r.leito)) for r in leitos]

    def test_nenhuma_linha_se_perde(self):
        for r, caso in self.cada():
            with caso:
                self.assertEqual([n for n, _ in r.perdidas], [])

    def test_blocos_fixos_no_contrato(self):
        for r, caso in self.cada():
            with caso:
                self.assertEqual(r.contrato, [])

    def test_blocos_fixos_iguais_de_20_12_em_diante(self):
        for r, caso in self.cada(so_exigidos=True):
            with caso:
                self.assertEqual({b.nome: [n for n, _ in b.diferentes] for b in r.blocos if not b.igual}, {})
                self.assertTrue(r.fixos_iguais, "nenhum bloco fixo reconhecido")

    def test_sinais_vitais_e_laboratorio_na_gramatica_de_20_12_em_diante(self):
        """O que o motor escreve passa inteiro. O texto livre dele (exame, eventos, impressão, plano) só é listado."""
        for r, caso in self.cada(so_exigidos=True):
            with caso:
                self.assertEqual([(secao, motivo, n) for secao, motivo, n, _ in r.recusadas], [])
                if r.documento == "evolução":  # a admissão não tem as duas seções
                    self.assertTrue(all(r.do_dia.get(s) for s in CR.gramatica.DO_MOTOR), r.do_dia)


if __name__ == "__main__":
    unittest.main()
