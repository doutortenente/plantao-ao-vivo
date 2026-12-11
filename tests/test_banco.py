# -*- coding: utf-8 -*-
"""O banco do plantão (plantao_ao_vivo/banco): guardar troca o plantão inteiro, a consulta só lê, e o que sai do
banco tem a mesma forma do que sai dos arquivos. Rodar: uv run pytest"""
import copy
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from plantao_ao_vivo import banco, etapas
from plantao_ao_vivo.banco import carga, consulta
from plantao_ao_vivo.entrega import plantao_sync
from plantao_ao_vivo.exames import labs_72h
from plantao_ao_vivo.gerador import gerar_docx
from plantao_ao_vivo.preparo import evolucao_anterior
from test_pipelines import DADOS, kedro, pasta_com

NOME = DADOS["leitos"][0]["nome"]
LEITO = banco.leito(DADOS["leitos"][0]["leito"])
TEXTO = etapas.calcular(DADOS)[0]
COLETAS = {LEITO: [(datetime(2025, 12, 31, 6, 0), {"HB": "10,1", "CR": "1,4"}, "HEMOGRAMA"),
                   (datetime(2026, 1, 1, 6, 30), {"HB": "9,8", "CR": "1,2"}, "HEMOGRAMA")]}


def plantao(data="01/01/2026", turno="diurno", unidade="UTI 2", leitos=None):
    dados = copy.deepcopy(DADOS)
    dados["meta"].update(data=data, turno=turno, unidade=unidade)
    if leitos is not None:
        dados["leitos"] = leitos
    return dados


def outro_leito(numero, nome):
    return {**copy.deepcopy(DADOS["leitos"][0]), "leito": numero, "nome": nome}


def laudo(coleta, nome, **valores):
    nomes = {"HB": "HEMOGLOBINA", "CR": "CREATININA"}
    linhas = [f"Paciente: {nome}"] + [f"               {nomes[k]}                          {v} mg/dL"
                                      for k, v in valores.items()]
    return "\n".join(linhas + [f"               Data da Coleta: {coleta}          Resultado liberado em: {coleta}"])


class ComBanco(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.arq = self.tmp / "banco" / "plantao.duckdb"

    def linhas(self, sql):
        return consulta.ler(self.arq, sql)


class Guardar(ComBanco):
    def test_guarda_o_plantao_leito_a_leito(self):
        guardado = carga.guardar(self.arq, DADOS, TEXTO, COLETAS, "01-01-26-uti2")
        self.assertEqual((guardado["plantao"], guardado["leitos"], guardado["coletas"], guardado["valores"]),
                         ("UTI2|2026-01-01|diurno", 1, 2, 4))
        [p] = consulta.plantoes(self.arq)
        self.assertEqual((p["unidade"], p["data"], p["turno"], p["pasta"], p["leitos"]),
                         ("UTI 2", date(2026, 1, 1), "diurno", "01-01-26-uti2", 1))
        [l] = self.linhas("SELECT * FROM leitos")
        self.assertEqual((l["leito"], l["nome"], l["paciente"]), (LEITO, NOME, "PACIENTE FICTICIO DE EXEMPLO"))
        self.assertEqual(json.loads(l["dados"]), DADOS["leitos"][0])  # o leito inteiro, como foi escrito
        self.assertEqual(l["texto"] + "\n", TEXTO if TEXTO.endswith("\n") else TEXTO + "\n")
        self.assertEqual(self.linhas("SELECT dados->>'idade_sexo' AS x FROM leitos")[0]["x"],
                         DADOS["leitos"][0]["idade_sexo"])  # dá para consultar por dentro do JSON

    def test_guardar_de_novo_troca_tudo_daquele_plantao(self):
        dois = plantao(leitos=[DADOS["leitos"][0], outro_leito("98", "OUTRO PACIENTE")])
        carga.guardar(self.arq, dois, TEXTO, {**COLETAS, "98": COLETAS[LEITO]}, "a")
        carga.guardar(self.arq, plantao(data="02/01/2026"), TEXTO, COLETAS, "b")
        carga.guardar(self.arq, DADOS, TEXTO, None, "a")  # corrigido: um leito a menos e sem exame
        self.assertEqual(self.linhas("SELECT plantao, count(*) AS n FROM leitos GROUP BY 1 ORDER BY 1"),
                         [{"plantao": "UTI2|2026-01-01|diurno", "n": 1}, {"plantao": "UTI2|2026-01-02|diurno", "n": 1}])
        self.assertEqual(self.linhas("SELECT DISTINCT plantao FROM exames"), [{"plantao": "UTI2|2026-01-02|diurno"}])
        self.assertEqual(len(consulta.plantoes(self.arq)), 2)

    def test_erro_no_meio_deixa_o_banco_como_estava(self):
        carga.guardar(self.arq, DADOS, TEXTO, COLETAS, "a")
        antes = self.linhas("SELECT * FROM exames ORDER BY ALL")
        with self.assertRaises(banco.Erro) as erro:
            carga.guardar(self.arq, DADOS, "outro texto", {LEITO: [("não é data", {"HB": "1"}, "X")]}, "a")
        self.assertIn("ficou como estava", str(erro.exception))
        self.assertEqual(self.linhas("SELECT * FROM exames ORDER BY ALL"), antes)
        self.assertEqual(self.linhas("SELECT texto FROM leitos")[0]["texto"] + "\n", TEXTO.rstrip("\n") + "\n")

    def test_plantao_sem_identidade_nao_entra(self):
        for meta, trecho in (({"data": "2026-01-01"}, "dd/mm/aaaa"), ({"unidade": ""}, "sem unidade"),
                             ({"turno": " "}, "sem unidade ou sem turno")):
            dados = plantao()
            dados["meta"].update(meta)
            with self.assertRaises(banco.Erro) as erro:
                carga.guardar(self.arq, dados, TEXTO)
            self.assertIn(trecho, str(erro.exception))
        with self.assertRaises(banco.Erro) as erro:
            carga.guardar(self.arq, plantao(leitos=[DADOS["leitos"][0]] * 2), TEXTO)
        self.assertIn("duas vezes", str(erro.exception))
        self.assertEqual(consulta.plantoes(self.arq), [])

    def test_banco_que_nao_abre_vira_uma_frase(self):
        self.arq.parent.mkdir(parents=True)
        self.arq.mkdir()  # uma pasta no lugar do arquivo
        with self.assertRaises(banco.Erro) as erro:
            carga.guardar(self.arq, DADOS, TEXTO)
        self.assertIn("não consegui abrir o banco", str(erro.exception))


class Consultar(ComBanco):
    def test_banco_que_nao_existe_nao_e_erro(self):
        self.assertEqual(consulta.plantoes(self.arq), [])
        self.assertIsNone(consulta.anterior(self.arq))
        self.assertEqual(consulta.coletas(self.arq, "UTI 2", NOME), [])
        self.assertFalse(self.arq.exists())  # consultar não cria o arquivo

    def test_arquivo_que_nao_e_banco_vira_uma_frase(self):
        self.arq.parent.mkdir(parents=True)
        self.arq.write_text("isto não é um banco", encoding="utf-8")
        with self.assertRaises(banco.Erro):
            consulta.plantoes(self.arq)

    def test_o_anterior_e_o_mais_recente_pela_data_e_pelo_turno(self):
        for data, turno, pasta in (("02/01/2026", "diurno", "c"), ("01/01/2026", "noturno", "b"),
                                   ("01/01/2026", "diurno", "a"), ("31/12/2025", "noturno", "z")):
            carga.guardar(self.arq, plantao(data, turno), TEXTO, None, pasta)
        self.assertEqual([p["pasta"] for p in consulta.plantoes(self.arq)], ["c", "b", "a", "z"])
        self.assertEqual(consulta.anterior(self.arq)["pasta"], "c")
        self.assertEqual(consulta.anterior(self.arq, fora_da_pasta="c")["pasta"], "b")  # o de agora não conta
        self.assertEqual(consulta.descricao(consulta.anterior(self.arq)), "UTI 2, 02/01/2026 diurno")

    def test_com_duas_unidades_nao_escolhe_sozinho(self):
        carga.guardar(self.arq, plantao("01/01/2026"), TEXTO, None, "a")
        carga.guardar(self.arq, plantao("02/01/2026", unidade="UTI 3"), TEXTO, None, "b")
        with self.assertRaises(banco.Erro) as erro:
            consulta.anterior(self.arq)
        self.assertIn("UTI 2, UTI 3", str(erro.exception))
        self.assertEqual(consulta.anterior(self.arq, "uti2")["pasta"], "a")  # "UTI 2" e "uti2" são a mesma
        self.assertEqual(consulta.anterior(self.arq, "UTI 3")["pasta"], "b")
        self.assertIsNone(consulta.anterior(self.arq, "UTI 9"))

    def test_a_evolucao_do_banco_e_a_mesma_do_word_gerado(self):
        carga.guardar(self.arq, DADOS, TEXTO, None, "a")
        lidos, textos = consulta.evolucao_anterior(self.arq, consulta.anterior(self.arq))
        pronto, _ = etapas.validar(DADOS)
        gerar_docx.gerar_evolucoes(pronto, self.tmp / "evolucoes.docx")
        do_word, avisos = evolucao_anterior.ler(evolucao_anterior.linhas_do_arquivo(self.tmp / "evolucoes.docx"))
        self.assertEqual(avisos, [])
        do_banco = dict(lidos[LEITO])
        self.assertEqual((do_banco.pop("nome"), do_banco.pop("origem")), (NOME, "banco: UTI 2, 01/01/2026 diurno"))
        self.assertEqual(do_banco, do_word[LEITO])
        self.assertTrue(do_banco["exame_fisico"] and do_banco["plano_anterior"])
        self.assertTrue(textos[LEITO].startswith(f"LEITO {LEITO} — {NOME}"))

    def test_exames_do_paciente_uma_vez_so_e_com_o_valor_mais_novo(self):
        carga.guardar(self.arq, DADOS, TEXTO, COLETAS, "a")
        corrigido = {LEITO: [(datetime(2026, 1, 1, 6, 30), {"HB": "9,9", "CR": "1,2"}, "HEMOGRAMA"),
                             (datetime(2026, 1, 2, 6, 0), {"HB": "9,1"}, "HEMOGRAMA")]}
        carga.guardar(self.arq, plantao("02/01/2026"), TEXTO, corrigido, "b")
        carga.guardar(self.arq, plantao("02/01/2026", unidade="UTI 3"), TEXTO, COLETAS, "c")  # outra unidade
        outro = plantao("03/01/2026", leitos=[outro_leito(LEITO, "OUTRO PACIENTE")])  # mesmo leito, outro paciente
        carga.guardar(self.arq, outro, TEXTO, {LEITO: [(datetime(2026, 1, 3, 6, 0), {"HB": "15"}, "HEMOGRAMA")]}, "d")
        self.assertEqual(consulta.coletas(self.arq, "uti 2", "paciente ficticio de exemplo"), [
            (datetime(2025, 12, 31, 6, 0), {"CR": "1,4", "HB": "10,1"}, "HEMOGRAMA"),
            (datetime(2026, 1, 1, 6, 30), {"CR": "1,2", "HB": "9,9"}, "HEMOGRAMA"),
            (datetime(2026, 1, 2, 6, 0), {"HB": "9,1"}, "HEMOGRAMA")])
        self.assertEqual(len(consulta.coletas(self.arq, "UTI 2", NOME, desde=datetime(2026, 1, 1))), 2)
        self.assertEqual(consulta.coletas(self.arq, "UTI 2", "PACIENTE FICTICIO"), [])  # nome pela metade não acha
        self.assertEqual(consulta.coletas(self.arq, "UTI 2", ""), [])

    def test_os_exames_do_banco_servem_ao_laboratorio_seriado(self):
        carga.guardar(self.arq, DADOS, TEXTO, COLETAS, "a")
        with mock.patch.object(labs_72h, "largura_cm", lambda txt, pt=10: len(txt) * 0.14):
            bloco = labs_72h.bloco(consulta.coletas(self.arq, "UTI 2", NOME))
        self.assertEqual(bloco["lab_titulo"], "LABORATÓRIO 31/12 => 01/01")
        self.assertIn("Hb 10,1 => 9,8", " | ".join(bloco["lab"]))

    def test_linha_de_comando_so_le(self):
        carga.guardar(self.arq, DADOS, TEXTO, COLETAS, "a")
        saida = io.StringIO()
        with redirect_stdout(saida):
            self.assertEqual(consulta.main(["--banco", str(self.arq)]), 0)
            self.assertEqual(consulta.main(["SELECT leito, nome FROM leitos", "--banco", str(self.arq)]), 0)
        self.assertIn("1 plantão(ões) guardado(s)", saida.getvalue())
        self.assertIn(f"{LEITO}\t{NOME}", saida.getvalue())
        erro = io.StringIO()
        with redirect_stderr(erro):
            self.assertEqual(consulta.main(["DELETE FROM leitos", "--banco", str(self.arq)]), 2)
        self.assertIn("ERRO: a consulta não rodou", erro.getvalue())
        self.assertEqual(len(self.linhas("SELECT 1 FROM leitos")), 1)


class ExamesDaPasta(ComBanco):
    def site(self, *pacientes):
        (self.tmp / "labs-site.json").write_text(json.dumps({"pacientes": [
            {"leito": leito, "nome": nome, "valores": [["2026-01-01T09:30:00Z", "HB", "9,8", "HEMOGRAMA"]]}
            for leito, nome in pacientes]}), encoding="utf-8")

    def test_painel_do_site_entra_quando_o_nome_e_o_do_leito(self):
        self.site((LEITO, "Paciente Fictício de Exemplo"))
        coletas, avisos = carga.exames_da_pasta(self.tmp, DADOS)
        self.assertEqual(coletas, {LEITO: [(datetime(2026, 1, 1, 6, 30), {"HB": "9,8"}, "HEMOGRAMA")]})  # Brasília
        self.assertEqual(avisos, [])

    def test_painel_com_outro_nome_ou_outro_leito_fica_de_fora(self):
        self.site((LEITO, "OUTRO PACIENTE"), ("07", NOME))
        coletas, avisos = carga.exames_da_pasta(self.tmp, DADOS)
        self.assertEqual(coletas, {})
        self.assertEqual(len(avisos), 2)
        self.assertIn("leito 07 não está no plantão", avisos[0])
        self.assertIn(f"o nome do leito {LEITO} não é o do plantão", avisos[1])

    def test_laudo_em_texto_so_entra_com_o_nome_do_paciente_escrito_nele(self):
        labs = self.tmp / "preparo" / "labs"
        labs.mkdir(parents=True)
        (labs / f"{LEITO}-labs-01-01-26.txt").write_text(laudo("01/01/2026 06:30:00", NOME, HB="9,80"), "utf-8")
        (labs / f"{LEITO}-labs-31-12-25.txt").write_text(laudo("31/12/2025 06:00:00", "OUTRO PACIENTE", HB="7,00"),
                                                         "utf-8")
        coletas, avisos = carga.exames_da_pasta(self.tmp, DADOS)
        self.assertEqual([(q, f) for q, _, f in coletas[LEITO]],
                         [(datetime(2026, 1, 1, 6, 30), f"{LEITO}-labs-01-01-26.txt")])
        self.assertEqual(len(avisos), 1)
        self.assertIn("não aparece no laudo", avisos[0])

    def test_pasta_sem_exame_nao_e_erro(self):
        self.assertEqual(carga.exames_da_pasta(self.tmp, DADOS), ({}, []))
        (self.tmp / "labs-site.json").write_text("{quebrado", encoding="utf-8")
        self.assertEqual(carga.exames_da_pasta(self.tmp, DADOS),
                         ({}, ["labs-site.json não é JSON: os exames do site não foram guardados"]))


class OndeFica(unittest.TestCase):
    def test_o_que_foi_dito_depois_a_variavel_depois_a_pasta_dos_plantoes(self):
        with mock.patch.dict(os.environ, {"PLANTAO_BANCO": "/b/da-variavel.duckdb", "PLANTAO_LOCAL": "/plantoes"}):
            self.assertEqual(banco.caminho("/a/dito.duckdb"), Path("/a/dito.duckdb"))
            self.assertEqual(banco.caminho(), Path("/b/da-variavel.duckdb"))
            del os.environ["PLANTAO_BANCO"]
            self.assertEqual(banco.caminho(""), Path("/plantoes/banco/plantao.duckdb"))
            del os.environ["PLANTAO_LOCAL"]
            self.assertEqual(banco.caminho(None), banco.PASTA_DOS_PLANTOES / "banco" / "plantao.duckdb")

    def test_a_pasta_dos_plantoes_e_a_do_sync(self):
        self.assertEqual(banco.PASTA_DOS_PLANTOES.name, "DOCS-E-RASCUNHOS-PLANTOES")
        self.assertEqual(plantao_sync.ARQUIVO_DO_BANCO, banco.caminho())  # o sync copia o arquivo que o banco usa

    def test_o_nome_da_pasta_do_plantao(self):
        self.assertEqual(banco.rotulo("/x/06-12-26-uti2-not/trabalho"), "06-12-26-uti2-not")
        self.assertEqual(banco.rotulo("/x/06-12-26-uti2-not"), "06-12-26-uti2-not")
        self.assertEqual((banco.leito(7), banco.leito("07"), banco.leito(" 12 ")), ("07", "07", "12"))
        self.assertEqual(banco.paciente("  José  d'Ávila-Souza "), "JOSE D AVILA SOUZA")


class Comandos(ComBanco):
    """`kedro run --pipelines=guardar` e a evolução anterior do banco no `preparar`, como o operador roda."""

    def guardado(self, pasta="01-01-26-uti2"):
        trabalho = pasta_com(self.tmp / pasta / "trabalho")
        r = kedro(trabalho, "--pipelines=guardar", banco=self.arq)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def test_guardar_diz_o_que_guardou_e_onde(self):
        r = self.guardado()
        self.assertIn(f"Banco: UTI 2, 01/01/2026 diurno guardado em {self.arq}: 1 leito(s), 0 valor(es) de exame",
                      r.stderr)
        self.assertEqual(consulta.plantoes(self.arq)[0]["pasta"], "01-01-26-uti2")
        self.assertFalse((self.tmp / "01-01-26-uti2" / "trabalho" / "saida").exists())  # guardar não gera documento

    def test_guardar_nao_passa_json_fora_do_contrato(self):
        dados = copy.deepcopy(DADOS)
        del dados["leitos"][0]["ficha"]
        r = kedro(pasta_com(self.tmp / "p", dados), "--pipelines=guardar", banco=self.arq)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertFalse(self.arq.exists())

    def test_banco_que_nao_abre_para_com_2_e_uma_frase(self):
        self.arq.mkdir(parents=True)
        r = kedro(pasta_com(self.tmp / "p"), "--pipelines=guardar", banco=self.arq)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("ERRO: não consegui abrir o banco", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_preparar_traz_do_banco_a_evolucao_do_leito_que_veio_sem_arquivo(self):
        self.guardado()
        novo = self.tmp / "02-01-26-uti2" / "trabalho"
        (novo / "entrada").mkdir(parents=True)
        (novo / "entrada" / "prescricao.txt").write_text("PRESCRIÇÃO", encoding="utf-8")
        r = kedro(novo, "--pipelines=preparar", banco=self.arq)
        self.assertEqual(r.returncode, 0, r.stderr)
        evolucoes = json.loads((novo / "preparo" / "evolucao_anterior.json").read_text(encoding="utf-8"))
        self.assertEqual(evolucoes[LEITO]["origem"], "banco: UTI 2, 01/01/2026 diurno")
        self.assertEqual(evolucoes[LEITO]["nome"], NOME)
        self.assertTrue(evolucoes[LEITO]["exame_fisico"])
        manifest = json.loads((novo / "preparo" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["evolucao_do_banco"], {"plantao": "UTI 2, 01/01/2026 diurno", "leitos": [LEITO]})
        self.assertIn("veio do banco (UTI 2, 01/01/2026 diurno)", manifest["avisos"][-1])
        self.assertIn(f"L{LEITO} {NOME}", r.stderr)
        self.assertTrue((novo / "preparo" / "evolucao-do-banco.txt").read_text("utf-8").startswith(f"LEITO {LEITO}"))

    def test_o_arquivo_de_evolucao_vale_mais_que_o_banco(self):
        self.guardado()
        novo = self.tmp / "02-01-26-uti2" / "trabalho"
        (novo / "entrada").mkdir(parents=True)
        do_medico = TEXTO.replace("Neurológico:", "Neurológico: ALTERADO À MÃO,")
        self.assertNotEqual(do_medico, TEXTO)
        (novo / "entrada" / "01-01-26-evolucoes.txt").write_text(do_medico, encoding="utf-8")
        r = kedro(novo, "--pipelines=preparar", banco=self.arq)
        self.assertEqual(r.returncode, 0, r.stderr)
        evolucoes = json.loads((novo / "preparo" / "evolucao_anterior.json").read_text(encoding="utf-8"))
        self.assertNotIn("origem", evolucoes[LEITO])
        self.assertIn("ALTERADO À MÃO", " ".join(evolucoes[LEITO]["exame_fisico"]))
        self.assertFalse((novo / "preparo" / "evolucao-do-banco.txt").exists())
        self.assertIn("Todo leito dele veio com arquivo de evolução", r.stderr)

    def test_preparar_de_novo_na_mesma_pasta_nao_usa_o_proprio_plantao(self):
        self.guardado()
        mesmo = self.tmp / "01-01-26-uti2" / "trabalho"
        (mesmo / "entrada").mkdir()
        (mesmo / "entrada" / "prescricao.txt").write_text("PRESCRIÇÃO", encoding="utf-8")
        r = kedro(mesmo, "--pipelines=preparar", banco=self.arq)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Banco: nenhum plantão guardado antes deste", r.stderr)
        self.assertFalse((mesmo / "preparo" / "evolucao_anterior.json").exists())


if __name__ == "__main__":
    unittest.main()
