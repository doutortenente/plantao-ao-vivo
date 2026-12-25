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
        self.assertEqual((r.perdidas, r.recusadas, r.contrato, r.fixos_iguais), ([], [], [], True))
        self.assertEqual(rodar(self.pasta)[0], 0)

    def test_o_que_o_motor_refaz_conta_a_parte(self):  # título, dia de UTI e D do antibiótico
        texto = GOLDEN.replace("EVOLUÇÃO DIURNA UTI 2 01/01/27", "EVOLUÇÃO DIURNA 01/01/27 - UTI 2")
        texto = texto.replace("em 3º dia", "em 03° dia").replace("(D2, I: 30/12/26 - Atual)\nNPT",
                                                                 "(DI: 30/12/26 - Atual)\nNPT")
        [r] = self.conferir(texto)
        self.assertEqual({b.nome: b.refeitas for b in r.blocos if b.refeitas},
                         {"cabeçalho": 1, "abertura": 1, "uso": 1})
        self.assertTrue(r.fixos_iguais)

    def test_linha_que_volta_diferente_da_o_numero_e_o_codigo_1(self):
        texto = GOLDEN.replace("Drogas Vasoativas: Noradrenalina", "Drogas Vasoativas: Noradrenalina 0,05 mcg/kg/min")
        [r] = self.conferir(texto)
        n = self.linha(texto, "Drogas Vasoativas")
        self.assertEqual([(b.nome, [x for x, _ in b.diferentes]) for b in r.blocos if b.diferentes], [("uso", [n])])
        self.assertEqual(r.perdidas, [])  # o aviso do leitor cita a linha
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertRegex(tela, rf"uso: 4 de 5.*linha {n}\b")

    def test_documento_de_antes_de_20_12_2026_so_lista(self):
        texto = GOLDEN.replace("UTI 2 01/01/27", "UTI 2 19/12/26").replace("Vasoativas: Nora", "Vasoativas: 2 Nora")
        [r] = self.conferir(texto)
        self.assertEqual((r.exigido, r.fixos_iguais), (False, False))
        self.assertEqual(rodar(self.pasta)[0], 0)

    def test_linha_que_o_leitor_perde_aparece(self):
        ler = CR.evolucao_anterior.ler

        def perde(linhas):
            leitos, avisos = ler(linhas)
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

    def test_linha_que_a_gramatica_recusa_e_listada_sem_mudar_o_codigo(self):
        texto = GOLDEN.replace("- Sistema Digestório:", "- TGI:").replace("Exame físico:", "Exame Físico Geral:")
        [r] = self.conferir(texto)
        self.assertEqual([(s, m, n) for s, m, n, _ in r.recusadas],
                         [("exame físico", "título", self.linha(texto, "Exame Físico Geral:")),
                          ("exame físico", "forma", self.linha(texto, "- TGI:"))])
        self.assertEqual(rodar(self.pasta)[0], 0)

    def test_campo_fora_do_contrato_e_listado(self):
        [r] = self.conferir(GOLDEN.replace("Dispositivos:\nIOT - Não.\n", "Dispositivos:\nIOT - Sim (35/13/26)\n"))
        self.assertEqual(len(r.contrato), 1, r.contrato)
        self.assertIn("dispositivos", r.contrato[0])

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

    def test_gramatica_sem_linha_recusada_de_20_12_em_diante(self):
        for r, caso in self.cada(so_exigidos=True):
            with caso:
                self.assertEqual([(secao, motivo, n) for secao, motivo, n, _ in r.recusadas], [])


if __name__ == "__main__":
    unittest.main()
