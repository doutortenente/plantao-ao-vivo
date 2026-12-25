# -*- coding: utf-8 -*-
"""O roteiro da skill plantao diz para onde vai cada campo que o leitor da evolução anterior devolve.

A tabela do passo "Blocos fixos" é conferida contra o leitor (as chaves que ele devolve) e contra o contrato (as
chaves que o leito aceita). A série de 72 h da ficha sai do JSON do leitor de exames; o caminho dos PDFs mora em
n8n/exames/README.md (conferido em test_docs_exames.py). Regra de formato fica no BRIEFING: as skills do plantão só
apontam. Rodar: python3 -m unittest discover -s tests -p test_skill_plantao.py
"""
import json
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import contrato  # noqa: E402
import evolucao_anterior  # noqa: E402
import validar  # noqa: E402

FIXTURES = RAIZ / "tests" / "fixtures"


def skill(nome):
    return (RAIZ / "skills" / nome / "SKILL.md").read_text(encoding="utf-8")


SKILL = skill("plantao")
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
        evolucao, admissao = (evolucao_anterior.linhas_do_arquivo(FIXTURES / arq)
                              for arq in ("evolucao-anterior-ficticia.txt", "admissao-ficticia.txt"))
        muc = next(i for i, linha in enumerate(evolucao) if linha.startswith("MUC:"))
        outra_ordem = [*evolucao[:muc], evolucao[muc + 1], evolucao[muc], *evolucao[muc + 2:]]  # alergias antes da MUC
        for linhas in (evolucao, admissao, outra_ordem):
            leitos, _ = evolucao_anterior.ler(linhas)
            for dados in leitos.values():
                campos |= set(dados)
        self.assertIn("ordem_antecedentes", campos)
        self.assertEqual(set(self.destinos), campos)

    def test_admissao_uti_vem_do_leitor_e_a_falta_tem_aviso(self):
        texto = (FIXTURES / "evolucao-anterior-ficticia.txt").read_text(encoding="utf-8")
        self.assertIn("em 3º dia", texto)
        leitos, avisos = evolucao_anterior.ler(texto.replace("em 3º dia", "em ?º dia").splitlines())
        self.assertNotIn("admissao_uti", leitos["99"])
        self.assertTrue(any("`admissao_uti` na mão" in a for a in avisos), avisos)
        self.assertRegex(" ".join(SKILL.split()), r"`admissao_uti` vem do leitor; quando falta, o aviso dele pede")

    def test_so_vai_com_a_mesma_chave_o_que_o_contrato_aceita(self):
        aceitos = set(contrato.carregar()["$defs"]["leito"]["properties"])
        mesma = {c for c, d in self.destinos.items() if d.startswith(MESMA_CHAVE)}
        self.assertEqual(mesma, set(self.destinos) & aceitos)
        self.assertTrue(mesma)


def itens(titulo):
    """Os itens numerados do passo, cada um numa linha só."""
    passo = SKILL.split(f"\n## {titulo}\n")[1].split("\n## ")[0]
    return [" ".join(i.split()) for i in re.split(r"^\d+\. ", passo, flags=re.M)[1:]]


class SerieDaFicha(unittest.TestCase):
    """Passo 3: um caminho por fonte, com a conta no labs_72h.py."""

    def test_o_json_dos_dois_leitores_vai_direto_ao_comando(self):
        com_valores = [i for i in itens("3. Laboratório") if "--valores" in i]
        self.assertEqual(len(com_valores), 1, com_valores)
        for trecho in ("`ler-exames-pelo-chrome`", "`ler-exames-pelo-n8n`", "`<plantão>/trabalho/labs-site.json`"):
            self.assertIn(trecho, com_valores[0])

    def test_so_com_pdf_vai_pelo_readme_dos_exames(self):
        apontam = [i for i in itens("3. Laboratório") if "série" in i and "PDF" in i]
        self.assertEqual(len(apontam), 1, apontam)
        self.assertNotIn("ler-exames-pelo-n8n", apontam[0])
        self.assertIn('`n8n/exames/README.md`, seção "Do leitor ao plantão"', apontam[0])


class RegraNoBriefing(unittest.TestCase):
    """A skill diz o campo do JSON ou a ação; a regra de formato está na seção citada do BRIEFING."""

    def test_o_que_muda_nos_blocos_fixos(self):
        passo = " ".join(SKILL.split("\n## 2. Blocos fixos")[1].split("\n## ")[0].split())
        self.assertIn('`docs/BRIEFING.md`, "O que muda a cada plantão"', passo)
        self.assertNotRegex(passo, r"deixou de valer|droga iniciada|problema novo|laudo novo")
        for campo in ("`fim`", "`troca`", "`antibioticos_previos`"):
            self.assertIn(campo, passo)

    def test_celula_ilegivel_da_folha(self):
        (item,) = [x for x in skill("ler-folha-de-controle").split("\n- ") if x.startswith("Célula ilegível")]
        self.assertIn('`"?"`', item)
        self.assertIn('`docs/BRIEFING.md`, "Leitura"', " ".join(item.split()))
        self.assertNotIn("tira da conta", item)

    def test_valor_ilegivel_na_admissao(self):
        texto = " ".join(skill("admissao-uti").split())
        self.assertNotRegex(texto, r"recusa `\?`|conta como dado sem fonte")
        self.assertRegex(texto, r"Valor ilegível: seção `## Admissão`")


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

    def test_o_json_ja_montado_e_uma_entrada(self):
        passo = " ".join(SKILL.split("\n## 6. JSON do plantão\n")[1].split("\n## ")[0].split())
        self.assertIn("JSON do plantão já montado", passo)
        self.assertIn("montar a `ficha` a partir de `prescricao_lida`", passo)
        self.assertIn("JSON do plantão já montado", " ".join(SKILL.split("---")[1].split()))


if __name__ == "__main__":
    unittest.main()
