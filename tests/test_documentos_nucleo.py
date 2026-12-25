# -*- coding: utf-8 -*-
"""Os documentos do núcleo dizem o que o código faz.

O BRIEFING traz, em cada uma das doze partes, as linhas-padrão num bloco ```text com marcadores <...>. Aqui, cada linha
que o motor escreve casa com uma linha-padrão da parte dela, e cada linha-padrão tem uma linha do motor que a usa. Os
outros testes conferem o modelo da admissão contra o gerador, os caminhos citados e o mapa do repositório.
Rodar: python3 -m unittest discover -s tests -p test_documentos_nucleo.py
"""
import copy
import json
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "gerador"), str(RAIZ / "tests")]
import gerar_admissao  # noqa: E402
import motor  # noqa: E402
from test_skills import SKILLS, verificar_caminhos  # noqa: E402

BRIEFING = (RAIZ / "docs" / "BRIEFING.md").read_text(encoding="utf-8")
SECOES = ["Sinais", "As doze partes", "Limiares", "O que muda a cada plantão", "Admissão", "Leitura"]
PARTES = ("cabecalho", "abertura", "antecedentes", "dispositivos", "uso", "exames_complementares", "vitais",
          "laboratorio", "exame_fisico", "evolucao", "impressao", "conduta")
NUCLEO = ("CLAUDE.md", "README.md", "PROJECT_ANATOMY.md", "docs/BRIEFING.md", "docs/formato-entrega.md",
          "docs/PENDENTE.md", "docs/instrucoes-projeto.md", "docs/superpowers/plans/2026-11-29-exames-navegador.md")

N = r"\d+(?:\.\d{3})*(?:,\d+)?"
MARCADORES = {"N": r"\d+", "n": r"\d+", "dd/mm/aa": r"\d\d/\d\d/\d\d", "dd-mm-aa": r"\d\d-\d\d-\d\d", "dd/mm": r"\d\d/\d\d",
              "dd/mm hh:mm": r"\d\d/\d\d \d\d:\d\d", "hh": r"\d\d", "valor": rf"-?{N}", "máx": N, "mín": N,
              "série": rf"{N}(?: => {N})*"}
CONTAGEM = re.compile(rf" \[(?:<N>x <limite>|\d+x [<>] {N})\]")  # os números moram na tabela de limiares


def secao(texto, titulo, nivel="##"):
    """O texto entre um título e o próximo do mesmo nível ou de nível acima."""
    m = re.search(rf"^{nivel} {re.escape(titulo)}\n(.*?)(?=^#{{2,{len(nivel)}}} |\Z)", texto, re.M | re.S)
    return m.group(1) if m else ""


def linhas_padrao(texto):
    blocos = re.findall(r"^```text\n(.*?)^```", texto, re.M | re.S)
    return [linha for b in blocos for linha in b.splitlines() if linha.strip()]


def expressao(padrao):
    """"PAS: <máx> - <mín> mmHg" -> expressão. <A|B> sem espaço é escolha literal; marcador livre é qualquer texto."""
    def marcador(m):
        nome = m.group(1)
        if "|" in nome and " " not in nome:
            return "(?:" + "|".join(map(re.escape, nome.split("|"))) + ")"
        return MARCADORES.get(nome, ".+")
    partes = re.split(r"(<[^<>\s][^<>]*>)", CONTAGEM.sub("", padrao))
    return "".join(re.sub(r"<(.+)>", marcador, p) if i % 2 else re.escape(p) for i, p in enumerate(partes))


def leito_com_as_variacoes():
    """O leito do exemplo com as formas que ele não tem: retirado, troca, prévios, alto fluxo, janelas diferentes."""
    plantao = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
    leito = plantao["leitos"][0]
    leito.pop("altura_cm")
    leito["dispositivos"] = [
        {"nome": "IOT"}, {"nome": "CVC", "sitio": "VJID", "inicio": "28/12", "fim": "30/12/25"},
        {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "01/01/26"},
        {"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"},
        {"nome": "SNE", "inicio": "30/12/25", "troca": {"nome": "SNG", "data": "01/01/26"}},
        "Outros - AVP em MSE (20G)"]
    leito["uso"] = {
        "dva": [], "sedacao": ["Midazolam", "Fentanil"], "npt": False, "tne": True,
        "antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"}, {"nome": "Vancomicina", "inicio": "31/12/25"}],
        "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"},
                                 {"nome": "Azitromicina", "inicio": "28/12/25", "fim": "28/12/25"}],
        "hemocomponentes": [{"item": "02CH", "data": "31/12/25"}]}
    leito["exames_complementares"] = ["Exames Externos:", "- TC de tórax (28/12/25): derrame.", "=> Demais achados: x."]
    leito["sup_o2"] = "CNAF 50 L/min FiO2 40%"
    leito["vitais"] = {"PAS": {"07": 100, "19": 80}, "SpO2": {"07": 95, "19": 90}}
    leito["ganhos"] = [{"nome": "dieta", "serie": {"07": 50, "14": 50}}]
    leito["perdas"] = [{"nome": "diurese SVD", "serie": {h: 10 for h in ("07", "09", "11", "13", "14")}}]
    leito["infusoes_continuas"] = [{"droga": "Vasopressina", "ampolas": 1, "diluente_ml": 99}]
    leito["laboratorio"] = ["Gaso (01/01 05:40): pH 7,31 / pCO2 34", "Outros: PCR 100 => 80 / INR 1,2"]
    leito["impressao"] = ["Choque séptico: em melhora.", "=> Foco pulmonar"]
    leito["conduta"] = ["1. Renal: UR e CR amanhã.", "2. Profilaxias: TEV: Enoxaparina; LAMG: Pantoprazol; "
                        "cabeceira 30º."]
    sem_peso = copy.deepcopy(leito)
    sem_peso.pop("peso_kg")
    sem_peso.update(vitais={}, uso={**leito["uso"], "antibioticos": [], "sedacao": []},
                    infusoes_continuas=[{"droga": "Noradrenalina", "ampolas": 4, "diluente_ml": 234, "ml_h": [3, 2]}])
    return {"meta": plantao["meta"], "leitos": [leito, sem_peso]}


def linhas_do_motor():
    """{parte: linhas} do exemplo e do leito com as variações, com o título e sem a contagem dos limiares."""
    exemplo = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
    por_parte = {p: [] for p in PARTES}
    for plantao in (exemplo, leito_com_as_variacoes()):
        plantao, _ = motor.preparar(plantao)
        for leito in plantao["leitos"]:
            r = motor.compute_leito(leito, plantao["meta"])
            por_parte["cabecalho"] += r["cabecalho"]
            for qual, titulo, linhas in r["secoes"]:
                linhas = motor.compactar(linhas) if qual == "vitais" else linhas
                por_parte[qual] += [CONTAGEM.sub("", x) for x in ([titulo] if titulo else []) + list(linhas)]
    return por_parte


class Briefing(unittest.TestCase):
    def test_as_seis_secoes_na_ordem(self):
        self.assertEqual(re.findall(r"^## (.+)$", BRIEFING, re.M), SECOES)

    def test_linhas_padrao_iguais_ao_que_o_motor_escreve(self):
        partes = secao(BRIEFING, "As doze partes")
        for n, (parte, linhas) in enumerate(linhas_do_motor().items(), 1):
            titulo = re.search(rf"^### {n}\. (.+)$", partes, re.M)
            padroes = linhas_padrao(secao(partes, f"{n}. {titulo.group(1)}", "###")) if titulo else []
            with self.subTest(parte=f"{n}. {parte}"):
                self.assertTrue(padroes, f"falta a parte \"### {n}. ...\" com o bloco ```text")
                for linha in linhas:
                    self.assertTrue(any(re.fullmatch(expressao(p), linha) for p in padroes),
                                    f"o motor escreve \"{linha}\" e nenhuma linha-padrão da parte casa")
                for p in padroes:
                    self.assertTrue(any(re.fullmatch(expressao(p), linha) for linha in linhas),
                                    f"linha-padrão que o motor não escreve no exemplo nem nas variações: \"{p}\"")

    def test_modelo_da_admissao_na_ordem_que_o_gerador_le(self):
        def rotulos(linhas):
            return [m.group(0) if m else x.strip() for x in linhas
                    if (m := gerar_admissao.EM_LINHA.match(x)) or x.strip() in gerar_admissao.SECOES]
        modelo = linhas_padrao(secao(BRIEFING, "Admissão"))
        nota = (RAIZ / "tests" / "fixtures" / "admissao-ficticia.txt").read_text(encoding="utf-8").splitlines()
        self.assertTrue(modelo, "falta o modelo da admissão")
        self.assertEqual([re.sub(r"\(.*?\)", "()", x) for x in rotulos(modelo)],
                         [re.sub(r"\(.*?\)", "()", x) for x in rotulos(nota)])
        for linha, padrao in zip(nota[:2], modelo):
            self.assertRegex(linha, rf"^{expressao(padrao)}$")


class DocumentosDoNucleo(unittest.TestCase):
    def test_caminhos_citados_existem(self):
        base = RAIZ / "skills" / "plantao" / "SKILL.md"  # o verificador das skills resolve a partir da raiz também
        for doc in NUCLEO:
            with self.subTest(doc):
                texto = (RAIZ / doc).read_text(encoding="utf-8")
                faltas = [f.replace(str(base), doc) for f in verificar_caminhos(texto, base, RAIZ)]
                self.assertEqual(faltas, [])

    def test_anatomia_cita_cada_pasta_e_cada_arquivo_do_gerador(self):
        texto = (RAIZ / "PROJECT_ANATOMY.md").read_text(encoding="utf-8")
        itens = [p.relative_to(RAIZ).as_posix() for pasta in ("gerador", "gerador/motor", "gerador/contrato", "docs",
                                                              "n8n/exames", "extracao-web", "sync")
                 for p in sorted((RAIZ / pasta).iterdir()) if p.is_file() and p.suffix != ".pyc"]
        faltam = [i for i in itens + [f"skills/{s}/" for s in SKILLS] if f"`{i}`" not in texto]
        self.assertEqual(faltam, [], "acrescente ao mapa")

    def test_decisoes_de_dezembro_registradas(self):
        texto = (RAIZ / "docs" / "DECISOES.md").read_text(encoding="utf-8")
        for data in ("13/12/2026", "15/12/2026", "20/12/2026", "24/12/2026", "25/12/2026"):
            with self.subTest(data):
                self.assertRegex(texto, rf"(?m)^\| {data} \| \S")


if __name__ == "__main__":
    unittest.main()
