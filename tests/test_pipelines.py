# -*- coding: utf-8 -*-
"""Os comandos do Kedro (`uv run kedro run ...`) têm de dar o mesmo resultado que o código que eles ligam,
e parar com uma frase e o código de saída certo, sem pilha de erro. Rodar: uv run pytest"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from plantao_ao_vivo import etapas, pipeline_registry
from plantao_ao_vivo.motor import build_passagem as motor
from plantao_ao_vivo.pipelines import nos

RAIZ = Path(__file__).resolve().parents[1]
EXEMPLO = RAIZ / "data" / "exemplo" / "plantao.json"
DADOS = json.loads(EXEMPLO.read_text(encoding="utf-8"))
TEM_PDF = bool(shutil.which("soffice") and shutil.which("pdfinfo"))
EVOLUCAO, FICHA = "01-01-26-uti2-evolucoes-diurno.docx", "01-01-26-uti2-ficha-cola-diurno.docx"


SEM_BANCO = Path(tempfile.gettempdir()) / "plantao-ao-vivo-teste-sem-banco" / "plantao.duckdb"


def kedro(pasta, *args, params="", banco=SEM_BANCO):
    """Roda `kedro run` como o operador roda, apontando para a pasta do plantão.

    O banco do teste nunca é o de verdade: sem dizer qual, é um arquivo que não existe."""
    return subprocess.run([sys.executable, "-m", "kedro", "run", f"--params=pasta={pasta}{params}", *args],
                          cwd=RAIZ, capture_output=True, text=True, timeout=600,
                          env={**os.environ, "PLANTAO_BANCO": str(banco)})


def pasta_com(pasta, dados=DADOS):
    """Põe o JSON do plantão na pasta, como o Claude faz depois de ler o material."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "plantao.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return pasta


def sem(caminho):
    """Cópia do exemplo sem a chave dita, como "leitos.0.ficha"."""
    dados = copy.deepcopy(DADOS)
    *pais, chave = caminho.split(".")
    alvo = dados
    for p in pais:
        alvo = alvo[int(p)] if p.isdigit() else alvo[p]
    del alvo[chave]
    return dados


class Registro(unittest.TestCase):
    def test_os_comandos(self):
        pipelines = pipeline_registry.register_pipelines()
        self.assertEqual(sorted(pipelines), ["__default__", "calcular", "exames", "gerar", "guardar", "preparar", "sasi", "validar"])
        self.assertIs(pipelines["__default__"], pipelines["gerar"])

    def test_o_gerar_valida_antes_e_entrega_por_ultimo(self):
        nomes = [n.name for n in pipeline_registry.register_pipelines()["gerar"].nodes]
        self.assertEqual(sorted(nomes), ["calcular", "conferir", "entregar", "gerar", "validar"])
        self.assertEqual((nomes[0], nomes[-1]), ("validar", "entregar"))

    def test_so_o_guardar_escreve_no_banco(self):
        pipelines = pipeline_registry.register_pipelines()
        com_banco = sorted(nome for nome, p in pipelines.items() if any(n.name == "guardar" for n in p.nodes))
        self.assertEqual(com_banco, ["guardar"])
        nomes = [n.name for n in pipelines["guardar"].nodes]
        self.assertEqual(nomes, ["validar", "calcular", "guardar"])


class Etapas(unittest.TestCase):
    """As funções que os dois comandos (o de sempre e o do Kedro) chamam."""

    def parou(self, codigo, trecho, func, *args):
        with self.assertRaises(etapas.Parou) as c:
            func(*args)
        self.assertEqual(c.exception.codigo, codigo)
        self.assertIn(trecho, str(c.exception))

    def test_arquivo_que_falta_ou_nao_e_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.parou(2, "não achei", etapas.ler, Path(tmp) / "plantao.json")
            (Path(tmp) / "plantao.json").write_text('{"meta": {}, "leitos": [', encoding="utf-8")
            self.parou(2, "não é um JSON válido (linha 1, coluna", etapas.ler, Path(tmp) / "plantao.json")
            self.assertEqual(etapas.ler(EXEMPLO), DADOS)

    def test_json_fora_da_estrutura_nao_estoura(self):
        for dados, trecho in (([], "tem de ser um objeto com `meta` e `leitos`, veio list"),
                              ({"meta": [], "leitos": []}, "`meta` tem de ser um objeto, veio list"),
                              ({"meta": {}, "leitos": {}}, "`leitos` tem de ser uma lista de leitos, veio dict"),
                              ({"meta": {}, "leitos": [1]}, "leitos[0] tem de ser um objeto (um leito), veio int"),
                              ({}, "nenhum leito no JSON")):
            with self.subTest(dados=dados):
                self.parou(2, trecho, etapas.validar, dados)

    def test_leito_sem_ficha(self):
        self.parou(2, "leito(s) 99 sem o bloco `ficha`", etapas.validar, sem("leitos.0.ficha"))

    def test_fora_do_contrato_lista_os_erros(self):
        self.parou(2, "- meta: falta `turno`", etapas.validar, sem("meta.turno"))

    def test_exemplo_passa_e_volta_com_os_dias(self):
        pronto, avisos = etapas.validar(DADOS)
        self.assertEqual(pronto, motor.preparar(DADOS)[0])
        self.assertIsInstance(avisos, list)

    def test_alerta_sobe_para_o_topo(self):
        self.assertEqual(etapas.juntar_avisos(["L1: a", "L1: ALERTA: b"], ["L2: c", "L2: ALERTA: d"]),
                         ["L1: ALERTA: b", "L2: ALERTA: d", "L1: a", "L2: c"])

    def test_liberar(self):
        self.assertIsNone(etapas.liberar({"nao_coube": []}, {"erros": []}))
        self.parou(3, "leito(s) 07 não couberam", etapas.liberar, {"nao_coube": ["07"]}, {"erros": []})
        self.parou(4, "a conferência achou 2 erro(s)", etapas.liberar, {"nao_coube": []}, {"erros": ["a", "b"]})


class Nos(unittest.TestCase):
    """Etapa que para vira o código de saída do `kedro run` (click), com a mesma frase."""

    def gerado(self, tmp, nao_coube=()):
        return {"evolucoes": Path(tmp) / EVOLUCAO, "ficha": Path(tmp) / FICHA, "pdf": None,
                "nao_coube": list(nao_coube), "historico": None}

    def test_parou_vira_falha_com_o_codigo(self):
        with self.assertRaises(nos.Falha) as c:
            nos.validar(sem("leitos.0.ficha"))
        self.assertEqual(c.exception.exit_code, 2)
        self.assertIn("leito(s) 99 sem o bloco `ficha`", c.exception.message)

    def test_erro_de_conferencia_escreve_o_rascunho_e_so_depois_para(self):
        pronto = motor.preparar(DADOS)[0]
        texto, avisos = motor.build(DADOS)
        conferido = {"erros": ["ficha-cola com 2 página(s) para 1 leito(s)"], "avisos": [], "pngs": []}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(nos.Falha) as c:
                nos.entregar(pronto, texto, avisos, self.gerado(tmp), conferido)
            self.assertEqual(c.exception.exit_code, 4)
            self.assertEqual((Path(tmp) / "evolucoes.txt").read_text(encoding="utf-8"), texto)
            mensagem = (Path(tmp) / "mensagem.md").read_text(encoding="utf-8")
            self.assertIn("**Não entregar ainda", mensagem)
            self.assertIn("ficha-cola com 2 página(s) para 1 leito(s)", mensagem)

    def test_leito_que_nao_coube_para_com_3(self):
        pronto = motor.preparar(DADOS)[0]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(nos.Falha) as c:
                nos.entregar(pronto, "texto", [], self.gerado(tmp, ["99"]), {"erros": [], "avisos": [], "pngs": []})
            self.assertEqual(c.exception.exit_code, 3)
            self.assertIn("leito 99 não coube em 1 folha", (Path(tmp) / "mensagem.md").read_text(encoding="utf-8"))


class Calcular(unittest.TestCase):
    def test_previa_igual_a_do_motor_e_fora_da_saida(self):
        texto, avisos = motor.build(DADOS)
        with tempfile.TemporaryDirectory() as tmp:
            pasta = pasta_com(tmp)
            r = kedro(pasta, "--pipelines=calcular")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((pasta / "previa" / "evolucoes.txt").read_text(encoding="utf-8"), texto)
            self.assertEqual(json.loads((pasta / "previa" / "avisos.json").read_text(encoding="utf-8")), avisos)
            # a prévia não pode mexer na saida/: é de lá que a entrega tira a versão anterior para comparar
            self.assertFalse((pasta / "saida").exists())


class Validar(unittest.TestCase):
    def test_exemplo_passa(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = kedro(pasta_com(tmp), "--pipelines=validar")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("Validação: OK", r.stderr)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["plantao.json"])  # não escreve nada

    def test_fora_do_contrato_para_com_2_e_a_lista(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = kedro(pasta_com(tmp, sem("meta.turno")), "--pipelines=validar")
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("- meta: falta `turno`", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertEqual(r.stderr.count("meta: falta `turno`"), 1)  # a frase sai uma vez só


class Gerar(unittest.TestCase):
    def test_do_json_a_entrega_igual_ao_comando_de_sempre(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = pasta_com(Path(tmp) / "novo")
            r = kedro(pasta, params=",sem_ajuste=true")  # sem dizer o pipeline: o padrão é o gerar
            # sem LibreOffice os Word saem, mas a conferência não deixa entregar (como no gerar_docx)
            self.assertEqual(r.returncode, 0 if TEM_PDF else 4, r.stderr)
            antigo = Path(tmp) / "antigo"
            subprocess.run([sys.executable, "-m", "plantao_ao_vivo.gerador.gerar_docx", str(pasta / "plantao.json"),
                            "--saida", str(antigo), "--sem-ajuste"], cwd=RAIZ, capture_output=True, text=True)
            nomes = sorted(p.name for p in (pasta / "saida").iterdir())
            self.assertEqual(nomes, sorted(p.name for p in antigo.iterdir()))
            self.assertIn(EVOLUCAO, nomes)
            self.assertIn(FICHA, nomes)
            for arquivo in ("evolucoes.txt", "mensagem.md"):
                self.assertEqual((pasta / "saida" / arquivo).read_text(encoding="utf-8"),
                                 (antigo / arquivo).read_text(encoding="utf-8"), arquivo)
            self.assertEqual((pasta / "saida" / "evolucoes.txt").read_text(encoding="utf-8"), motor.build(DADOS)[0])
            self.assertFalse((pasta / "previa").exists())

            # gerar de novo guarda a versão anterior e conta o que mudou
            r = kedro(pasta, params=",sem_ajuste=true")
            self.assertEqual(r.returncode, 0 if TEM_PDF else 4, r.stderr)
            self.assertIn("Versão anterior guardada em", r.stderr)
            self.assertIn("Mudou: nada no texto da evolução", r.stderr)
            self.assertEqual(len(list((pasta / "saida" / "historico").iterdir())), 1)

    def test_leito_sem_ficha_para_com_2_e_nada_sai(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = kedro(pasta_com(tmp, sem("leitos.0.ficha")), params=",sem_ajuste=true")
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("leito(s) 99 sem o bloco `ficha`", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["plantao.json"])

    def test_sem_o_json_do_plantao_para_com_2_e_diz_onde_ele_devia_estar(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = kedro(tmp)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn(f"não achei {Path(tmp) / 'plantao.json'}", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_json_quebrado_para_com_2_e_diz_a_linha(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "plantao.json").write_text('{"meta": {},\n "leitos": [', encoding="utf-8")
            r = kedro(tmp, "--pipelines=calcular")
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("não é um JSON válido (linha 2, coluna", r.stderr)
            self.assertNotIn("Traceback", r.stderr)


class Preparar(unittest.TestCase):
    def material(self, pasta):
        pasta.mkdir(parents=True)
        (pasta / "01-01-26-uti2-evolucoes.txt").write_text(motor.build(DADOS)[0], encoding="utf-8")

    def test_arruma_a_entrada_no_preparo(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.material(Path(tmp) / "entrada")
            r = kedro(tmp, "--pipelines=preparar")  # roda antes de o plantao.json existir
            self.assertEqual(r.returncode, 0, r.stderr)
            manifest = json.loads((Path(tmp) / "preparo" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([a["arquivo"] for a in manifest["arquivos"]], ["01-01-26-uti2-evolucoes.txt"])
            self.assertIn("01-01-26-uti2-evolucoes.txt: evolucao", r.stderr)

    def test_material_em_outra_pasta(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.material(Path(tmp) / "do-onedrive")
            r = kedro(Path(tmp) / "plantao", "--pipelines=preparar", params=f",entrada={Path(tmp) / 'do-onedrive'}")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((Path(tmp) / "plantao" / "preparo" / "manifest.json").exists())
            self.assertEqual([p.name for p in (Path(tmp) / "do-onedrive").iterdir()],
                             ["01-01-26-uti2-evolucoes.txt"])  # nada é escrito no material

    def test_sem_a_pasta_de_entrada_para_com_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = kedro(tmp, "--pipelines=preparar")
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn(f"não achei a pasta de entrada {Path(tmp) / 'entrada'}", r.stderr)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
