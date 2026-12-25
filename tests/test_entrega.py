# -*- coding: utf-8 -*-
"""entrega.py: a rodada do plantão, histórico, diff e rascunho do chat. Rodar: python3 -m unittest discover -s tests"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import entrega  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
AVISOS = ["L99: ALERTA: alergia a Dipirona e dipirona prescrito (dipirona)",
          "L99: SpO2: 1 aferição(ões) ilegível(is) fora do Máx - Mín (23 h)"]
TEM_PDF = bool(shutil.which("soffice") and shutil.which("pdfinfo") and shutil.which("pdftoppm"))
EVOLUCAO, FICHA = "01-01-26-uti2-evolucoes-diurno", "01-01-26-uti2-ficha-cola-diurno"


class Mensagem(unittest.TestCase):
    def test_formato(self):
        txt = entrega.mensagem(EXEMPLO, AVISOS, [Path("a.docx"), Path("b.docx")])
        primeira = txt.splitlines()[0]
        self.assertTrue(primeira.startswith("Saíram a evolução e a ficha-cola de 1 leito (a.docx, b.docx)"))
        self.assertIn("1 item para conferir", primeira)
        self.assertIn("- L99: alergia a Dipirona e dipirona prescrito (dipirona)", txt)
        self.assertIn("**Conferir**\n- L99: SpO2", txt)
        self.assertIn("- L99 Hemodinâmico: Noradrenalina para meta PAM >= 65 mmHg", txt)
        self.assertNotIn("Infeccioso", txt.split("**Conduta (metas)**")[1])  # sem meta numérica

    def test_plural(self):
        txt = entrega.mensagem(EXEMPLO, AVISOS + ["L99: outro aviso"], [Path("a.docx")])
        self.assertIn("2 itens para conferir", txt.splitlines()[0])
        self.assertIn("0 itens para conferir", entrega.mensagem(EXEMPLO, [], [Path("a.docx")]).splitlines()[0])

    def test_erro_de_conferencia_vem_antes(self):
        txt = entrega.mensagem(EXEMPLO, [], [Path("a.docx")], ["ficha-cola com 2 página(s) para 1 leito(s)"])
        self.assertIn("**Não entregar ainda", txt)

    def test_alerta_nao_se_repete_na_reentrega(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "mensagem.md").write_text(entrega.mensagem(EXEMPLO, AVISOS, []), encoding="utf-8")
            txt = entrega.mensagem(EXEMPLO, AVISOS, [], historico=Path(tmp))
        self.assertNotIn("alergia a Dipirona e dipirona", txt)
        self.assertIn("3 alerta(s) já dado(s)", txt)

    def test_alerta_de_rodada_nao_entregue_volta(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "mensagem.md").write_text(entrega.mensagem(EXEMPLO, AVISOS, [], ["2 páginas"]),
                                                    encoding="utf-8")
            txt = entrega.mensagem(EXEMPLO, AVISOS, [], historico=Path(tmp))
        self.assertIn("- L99: alergia a Dipirona e dipirona prescrito (dipirona)", txt)

    def test_alerta_de_outro_plantao_volta(self):  # revisão de 21/10: a pasta saida/ é a mesma todo dia
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "mensagem.md").write_text(entrega.mensagem(EXEMPLO, AVISOS, []), encoding="utf-8")
            outro = dict(EXEMPLO, meta=dict(EXEMPLO["meta"], data="02/01/2026"))
            txt = entrega.mensagem(outro, AVISOS, [], historico=Path(tmp))
        self.assertIn("- L99: alergia a Dipirona e dipirona prescrito (dipirona)", txt)
        self.assertNotIn("já dado(s)", txt)
        self.assertTrue(txt.rstrip().endswith("<!-- plantão: UTI 2 02/01/2026 diurno -->"), txt[-80:])


class Historico(unittest.TestCase):
    @staticmethod
    def texto(pas):
        return (f"01 - FULANO FICTÍCIO\nEVOLUÇÃO DIURNA UTI 2 01/01/26\n\nPAS: {pas}\n\n"
                "02 - BELTRANO FICTÍCIO\nEVOLUÇÃO DIURNA UTI 2 01/01/26\n\nPAS: 9\n")

    def test_leito_e_a_dupla_de_linhas_do_cabecalho(self):
        # linha "NN - Texto" sem o título embaixo é texto do leito, não outro leito
        antes = self.texto(1).replace("PAS: 1", "12 - Alta para enfermaria\nPAS: 1")
        self.assertEqual(entrega.diff_por_leito(antes, antes.replace("PAS: 1", "PAS: 2")),
                         {"01": ["-PAS: 1", "+PAS: 2"]})

    def test_guarda_e_compara(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "x.docx").write_text("v1"); (Path(tmp) / "evolucoes.txt").write_text(self.texto(1))
            h = entrega.guardar_anterior(tmp, ["x.docx", "evolucoes.txt", "nao-existe.pdf"])
            self.assertTrue((h / "x.docx").exists())
            self.assertFalse((Path(tmp) / "x.docx").exists())
            mudou = entrega.diff_por_leito((h / "evolucoes.txt").read_text(), self.texto(2))
        self.assertEqual(mudou, {"01": ["-PAS: 1", "+PAS: 2"]})

    def test_nada_para_guardar(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(entrega.guardar_anterior(tmp, ["x.docx"]))


class RodadaDoPlantao(unittest.TestCase):
    """entregar_plantao: a sequência inteira numa pasta temporária. Olha só a rodada e os arquivos da pasta."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.saida = Path(tmp.name) / "saida"
        self.plantao = copy.deepcopy(EXEMPLO)

    def test_leito_sem_ficha_e_recusado(self):
        del self.plantao["leitos"][0]["ficha"]
        rodada = entrega.entregar_plantao(self.plantao, self.saida)
        self.assertEqual((rodada.codigo, rodada.arquivos, rodada.relatorio), (2, (), ""))
        self.assertIn("\n- L99: falta `ficha`", rodada.relatorio_de_erro)
        self.assertFalse(self.saida.exists())

    def test_estrutura_errada_sai_com_a_mensagem_do_contrato_e_sem_traceback(self):
        def leito(**campos):
            return {**EXEMPLO, "leitos": [{**EXEMPLO["leitos"][0], **campos}]}
        for nome, dados, trecho in (
                ("meta como lista", {**EXEMPLO, "meta": []}, "meta` tem de ser objeto (veio uma lista)"),
                ("leito como texto", {**EXEMPLO, "leitos": ["99"]}, "leitos[0]: tem de ser objeto (veio \"99\")"),
                ("ficha.infusoes numérico", leito(ficha={**EXEMPLO["leitos"][0]["ficha"], "infusoes": 5}),
                 "L99: `ficha.infusoes` tem de ser lista"),
                ("ficha como texto", leito(ficha="x"), "L99: `ficha` tem de ser objeto"),
                ("leitos como objeto", {**EXEMPLO, "leitos": {}}, "`leitos` tem de ser lista de leitos"),
                ("sem leitos", {"meta": EXEMPLO["meta"]}, "falta `leitos`"),
                ("lista no lugar do plantão", [], "plantão: tem de ser JSON do plantão, contrato versão 2 (veio uma lista)")):
            with self.subTest(nome):
                arq = self.saida.parent / "plantao.json"
                arq.write_text(json.dumps(dados), encoding="utf-8")
                r = subprocess.run([sys.executable, str(RAIZ / "gerador" / "gerar_docx.py"), str(arq), "--saida",
                                    str(self.saida)], capture_output=True, text=True)
                self.assertNotIn("Traceback", r.stderr)
                self.assertEqual((r.returncode, r.stdout), (2, ""), r.stderr)
                self.assertTrue(r.stderr.startswith("ERRO: o JSON não passou na validação"), r.stderr)
                self.assertIn(trecho, r.stderr)
                self.assertFalse(self.saida.exists())

    def test_plantao_que_nao_passa_na_validacao_e_recusado(self):
        self.plantao["leitos"][0]["impressao"] = ["1. Choque séptico (revisar)"]
        rodada = entrega.entregar_plantao(self.plantao, self.saida)
        self.assertEqual((rodada.codigo, rodada.arquivos, rodada.relatorio), (2, (), ""))
        self.assertTrue(any("(revisar)" in e for e in rodada.erros), rodada.erros)
        self.assertTrue(rodada.relatorio_de_erro.startswith("ERRO: o JSON não passou na validação"))
        self.assertIn("\n- " + rodada.erros[0], rodada.relatorio_de_erro)
        self.assertFalse(self.saida.exists())

    def sem_libreoffice(self):
        """O caminho de busca sem programa nenhum, até o fim do teste."""
        vazia = self.saida.parent / "sem-programas"
        vazia.mkdir()
        troca = mock.patch.dict(os.environ, PATH=str(vazia))
        troca.start()
        self.addCleanup(troca.stop)

    def test_sem_libreoffice_o_ajuste_e_recusado(self):
        self.sem_libreoffice()
        rodada = entrega.entregar_plantao(self.plantao, self.saida)
        self.assertEqual((rodada.codigo, rodada.arquivos, rodada.relatorio), (2, (), ""))
        self.assertTrue(rodada.relatorio_de_erro.startswith("ERRO: o ajuste da ficha-cola precisa do LibreOffice"))
        self.assertFalse(self.saida.exists())

    @unittest.skipUnless(TEM_PDF, "sem LibreOffice/poppler")
    def test_rodada_que_passa(self):
        self.plantao["leitos"][0]["ficha"]["sistemas"].append(["NEURO", ["Dipirona 1 g EV 6/6 h => 06-12-18-24"]])
        rodada = entrega.entregar_plantao(self.plantao, self.saida)
        self.assertEqual((rodada.codigo, rodada.erros, rodada.relatorio_de_erro), (0, (), ""), rodada.relatorio)
        self.assertEqual(rodada.arquivos, tuple(self.saida / n for n in (EVOLUCAO + ".docx", FICHA + ".docx",
                                                                       FICHA + ".pdf")))
        self.assertEqual({p.name for p in self.saida.iterdir()},
                         {EVOLUCAO + ".docx", FICHA + ".docx", FICHA + ".pdf", "evolucoes.txt",
                          "mensagem.md", "paginas"})
        self.assertEqual(len(list((self.saida / "paginas").glob(FICHA + "-*.png"))), 1)
        self.assertTrue((self.saida / "paginas" / (EVOLUCAO + ".pdf")).exists())  # só para conferir as páginas
        self.assertIn(f"({EVOLUCAO}.docx, {FICHA}.docx, {FICHA}.pdf)",
                      (self.saida / "mensagem.md").read_text(encoding="utf-8").splitlines()[0])
        self.assertIn("ALERTA: alergia a Dipirona", rodada.avisos[0])  # segurança no topo do Conferir
        self.assertIn("- " + rodada.avisos[0], rodada.relatorio)
        self.assertIn("Conferência: OK", rodada.relatorio)
        self.assertTrue(rodada.relatorio.endswith(f"Rascunho do chat: {self.saida / 'mensagem.md'}"))

    @unittest.skipUnless(TEM_PDF, "sem LibreOffice/poppler")
    def test_refazer_diz_o_que_mudou(self):
        entrega.entregar_plantao(self.plantao, self.saida, ajuste=False)
        self.plantao["leitos"][0]["impressao"][0] = "Choque séptico de foco pulmonar, em melhora."
        rodada = entrega.entregar_plantao(self.plantao, self.saida, ajuste=False)
        [anterior] = (self.saida / "historico").iterdir()
        self.assertTrue((anterior / (FICHA + ".docx")).exists())
        self.assertIn(f"\nVersão anterior guardada em {anterior}. Mudou: L99 (2 linha(s))\n  L99:\n    -",
                      rodada.relatorio)
        self.assertIn("\n    +1. Choque séptico de foco pulmonar, em melhora.\n", rodada.relatorio)

    @unittest.skipUnless(TEM_PDF, "sem LibreOffice/poppler")
    def test_erro_na_conferencia_reprova(self):
        self.plantao["leitos"][0]["impressao"][0] = "Pele ilegível."
        rodada = entrega.entregar_plantao(self.plantao, self.saida, ajuste=False)
        self.assertEqual((rodada.codigo, rodada.arquivos, rodada.relatorio_de_erro), (4, (), ""), rodada.relatorio)
        self.assertEqual(len(rodada.erros), 1, rodada.erros)
        self.assertIn("nota de leitura no texto", rodada.erros[0])
        self.assertIn("Conferência: 1 erro(s)\n- ERRO: " + rodada.erros[0], rodada.relatorio)
        self.assertIn("**Não entregar ainda", (self.saida / "mensagem.md").read_text(encoding="utf-8"))
        self.assertTrue((self.saida / (EVOLUCAO + ".docx")).exists())

    def folha_que_nao_cabe(self):
        self.plantao["leitos"][0]["ficha"]["vigiar"] = [f"Pendência fictícia número {n}" for n in range(1, 81)]

    @unittest.skipUnless(TEM_PDF, "sem LibreOffice/poppler")
    def test_leito_que_nao_cabe_em_1_folha(self):
        self.folha_que_nao_cabe()
        self.plantao["leitos"][0]["impressao"][0] = "Pele ilegível."  # não caber vence o erro da conferência
        rodada = entrega.entregar_plantao(self.plantao, self.saida)
        self.assertEqual((rodada.codigo, rodada.arquivos), (3, ()), rodada.relatorio)
        self.assertIn("leito 99 não coube em 1 folha", rodada.erros)
        self.assertTrue(rodada.relatorio_de_erro.startswith("\nERRO: leito(s) 99 não couberam em 1 folha nem em 9 pt"))
        self.assertNotIn("leito 99 não coube", rodada.relatorio)
        self.assertIn("- leito 99 não coube em 1 folha\n", (self.saida / "mensagem.md").read_text(encoding="utf-8"))

    @unittest.skipUnless(TEM_PDF, "sem LibreOffice/poppler")
    def test_sem_ajuste_a_folha_que_estoura_e_reprovada(self):
        self.folha_que_nao_cabe()
        rodada = entrega.entregar_plantao(self.plantao, self.saida, ajuste=False)
        self.assertEqual((rodada.codigo, rodada.arquivos, rodada.relatorio_de_erro), (4, (), ""), rodada.relatorio)
        self.assertTrue(rodada.erros[-1].startswith("com a folga de medição de 1.5 cm"), rodada.erros)
        self.assertIn("- ERRO: " + rodada.erros[-1], rodada.relatorio)

    def test_sem_libreoffice_e_sem_ajuste_gera_os_word_e_reprova(self):
        self.sem_libreoffice()
        rodada = entrega.entregar_plantao(self.plantao, self.saida, ajuste=False)
        self.assertEqual((rodada.codigo, rodada.arquivos), (4, ()), rodada.relatorio)
        self.assertEqual(rodada.relatorio_de_erro, "AVISO: sem LibreOffice, o PDF da ficha-cola não foi gerado.")
        self.assertIn("sem LibreOffice/pdfinfo", rodada.erros[0])
        self.assertEqual({p.name for p in self.saida.iterdir()},
                         {EVOLUCAO + ".docx", FICHA + ".docx", "evolucoes.txt", "mensagem.md"})


if __name__ == "__main__":
    unittest.main()
