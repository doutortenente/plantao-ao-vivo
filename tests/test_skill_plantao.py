# -*- coding: utf-8 -*-
"""O roteiro da skill plantao diz para onde vai cada campo que o leitor da evolução anterior devolve.

A tabela do passo "Blocos fixos" é conferida contra o leitor (as chaves que ele devolve) e contra o contrato (as
chaves que o leito aceita). O passo do laboratório leva cada leitor de exames à série da ficha: a forma escrita para a
resposta do n8n é lida pelo labs_72h.py. Rodar: python3 -m unittest discover -s tests -p test_skill_plantao.py
"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import contrato  # noqa: E402
import evolucao_anterior  # noqa: E402
import labs_72h  # noqa: E402
import validar  # noqa: E402

SKILL = (RAIZ / "skills" / "plantao" / "SKILL.md").read_text(encoding="utf-8")
MESMA_CHAVE = "a mesma chave"


def destinos():
    """{campo do leitor: célula do destino} das linhas da tabela "| Do leitor | No JSON |"."""
    m = re.search(r"^\| Do leitor \| No JSON \|\n\|[-|]+\|\n((?:\|.*\n)+)", SKILL, re.M)
    linhas = [ln.strip("|").split("|") for ln in m.group(1).splitlines()] if m else []
    return {campo: destino.strip() for origem, destino in linhas for campo in re.findall(r"`(\w+)`", origem)}


class BlocosFixos(unittest.TestCase):
    def setUp(self):
        self.destinos = destinos()

    def test_cada_campo_do_leitor_tem_destino(self):
        campos = set()
        for arq in ("evolucao-anterior-ficticia.txt", "admissao-ficticia.txt"):
            leitos, _ = evolucao_anterior.ler(evolucao_anterior.linhas_do_arquivo(RAIZ / "tests" / "fixtures" / arq))
            for dados in leitos.values():
                campos |= set(dados)
        self.assertEqual(set(self.destinos), campos)

    def test_so_vai_com_a_mesma_chave_o_que_o_contrato_aceita(self):
        aceitos = set(contrato.carregar()["$defs"]["leito"]["properties"])
        mesma = {c for c, d in self.destinos.items() if d.startswith(MESMA_CHAVE)}
        self.assertEqual(mesma, set(self.destinos) & aceitos)
        self.assertTrue(mesma)


def itens(titulo):
    """Os itens numerados do passo, cada um numa linha só."""
    passo = SKILL.split(f"\n## {titulo}\n")[1].split("\n## ")[0]
    return [" ".join(i.split()) for i in re.split(r"^\d+\. ", passo, flags=re.M)[1:]]


# resposta do n8n (montar_resposta.js) para um leito fictício com soro em dois dias e uma gasometria com K
RESPOSTA_N8N = """
const { montarPaciente } = require(process.argv[1]);
const l = (coleta, grupo, exame, sigla, valor) => ({
  coleta, liberado: coleta, grupo, exame, sigla, valor, chave: exame });
console.log(JSON.stringify(montarPaciente({ leito: '09', nome: 'PACIENTE FICTICIO', desde: '2030-01-08' }, [
  l('2030-01-09T03:20:00.000Z', 'CREATININA', 'CREATININA', 'CR', '1,3'),
  l('2030-01-10T02:30:00.000Z', 'CREATININA', 'CREATININA', 'CR', '1,5'),
  l('2030-01-10T08:40:00.000Z', 'CREATININA', 'CREATININA', 'CR', '1,7'),
  l('2030-01-10T08:40:00.000Z', 'POTASSIO', 'POTASSIO', 'K', '4,1'),
  l('2030-01-10T08:45:00.000Z', 'GASOMETRIA ARTERIAL', 'pH', 'pH', '7,31'),
  l('2030-01-10T08:45:00.000Z', 'GASOMETRIA ARTERIAL', 'Potássio', 'K', '9,9'),
], { ref: '2030-01-10T15:00:00.000Z' })));
"""


class SerieDaFicha(unittest.TestCase):
    """Passo 3: `ficha.lab` e `ficha.lab_titulo` saem do labs_72h.py pelos dois leitores de exames."""

    def setUp(self):
        com_valores = [i for i in itens("3. Laboratório") if "--valores" in i]
        self.navegador = [i for i in com_valores if "exames-navegador" in i]
        self.n8n = [i for i in com_valores if "exames-lab" in i]

    def test_um_item_para_cada_leitor(self):
        self.assertEqual((len(self.navegador), len(self.n8n)), (1, 1))
        self.assertNotEqual(self.navegador, self.n8n)

    def test_a_forma_escrita_para_o_n8n_e_lida(self):
        self.assertTrue(self.n8n, "falta o item do exames-lab")
        forma = re.search(r'`(\{"pacientes".*?\})`', self.n8n[0])
        self.assertTrue(forma, "falta a forma do JSON")
        leitos, avisos = labs_72h.ler_valores(json.loads(forma.group(1)))
        self.assertEqual(avisos, [])
        self.assertEqual([(q.strftime("%d/%m %H:%M"), v) for c in leitos.values() for q, v, _ in c],
                         [("25/12 05:40", {"CR": "1,7"})])

    @unittest.skipUnless(shutil.which("node"), "sem node")
    def test_a_resposta_do_n8n_vira_a_serie(self):
        r = subprocess.run(["node", "-e", RESPOSTA_N8N, str(RAIZ / "n8n" / "exames" / "montar_resposta.js")],
                           capture_output=True, text=True, check=True)
        p = json.loads(r.stdout)
        self.assertNotIn("valores", p)
        valores = []
        for e in p["exames"]:  # a conversão que o item descreve
            self.assertTrue(e["sigla"])
            grupo = (re.search(r"\((.+)\)$", e["nome"]) or [None, e["nome"]])[1]
            for ponto in e["serie"].split(" | "):
                v, dia, mes, hora = re.fullmatch(r"(.+) \((\d\d)/(\d\d) (\d\d:\d\d)\)", ponto).groups()
                valores.append([f"2030-{mes}-{dia}T{hora}-03:00", e["sigla"], v, grupo])
        leitos, avisos = labs_72h.ler_valores({"pacientes": [{"leito": "09", "valores": valores}]})
        self.assertEqual(avisos, [])
        self.assertEqual(labs_72h.bloco(leitos["09"]),
                         {"lab_titulo": "LABORATÓRIO 09/01 => 10/01",
                          "lab": ["Cr 1,5 => 1,7", "K — => 4,1", "pH — => 7,31"]})


class Peso(unittest.TestCase):
    def test_vem_das_fontes_sem_perguntar(self):
        item = [i for i in itens("5. Prescrição") if i.startswith("Peso e altura")]
        self.assertEqual(len(item), 1)
        self.assertIn("sem perguntar", item[0])


class Bombas(unittest.TestCase):
    """Passo 5: a droga da tabela do motor vai em `infusoes_continuas`; a de fora, na linha manual da ficha."""

    def erros(self, mudar):
        plantao = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        mudar(plantao["leitos"][0])
        return validar.validar(plantao)[0]

    def test_o_item_separa_a_droga_de_fora_da_tabela(self):
        item = [i for i in itens("5. Prescrição") if "`infusoes_continuas`" in i]
        self.assertEqual(len(item), 1)
        for trecho in ("da tabela do motor", "gerador/schema-plantao.md", "fora da tabela", "`ficha.infusoes`"):
            self.assertIn(trecho, item[0])

    def test_o_validador_cobra_a_mesma_separacao(self):
        bomba = {"droga": "Esmolol", "ampolas": 1, "diluente_ml": 240, "ml_h": 5}
        erros = self.erros(lambda leito: leito["infusoes_continuas"].append(bomba))
        self.assertEqual(len(erros), 1, erros)
        self.assertIn("fora da tabela", erros[0])
        manual = ["DVA", ["Esmolol 2.500 mg/250 ml · 5 ml/h"]]
        self.assertEqual(self.erros(lambda leito: leito["ficha"]["infusoes"].append(manual)), [])


class Material(unittest.TestCase):
    def test_a_ultima_linha_do_sync_fala_da_rodada(self):
        item = itens("1. Trazer e arrumar o material")[0]
        self.assertRegex(item, r"última linha diz se a rodada ficou completa; ler também as linhas `AVISO`")

    def test_a_pagina_de_extracao_nao_e_o_readme(self):
        passo = " ".join(SKILL.split("\n## 6. JSON do plantão\n")[1].split("\n## ")[0].split())
        self.assertIn("página de extração (descrita em `extracao-web/README.md`)", passo)


if __name__ == "__main__":
    unittest.main()
