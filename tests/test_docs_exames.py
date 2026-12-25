# -*- coding: utf-8 -*-
"""Documentos da leitura dos exames: o comum às duas skills mora em n8n/exames/README.md, que bate com o código.

Rodar: python3 -m unittest discover -s tests -p test_docs_exames.py
"""
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
README = RAIZ / "n8n" / "exames" / "README.md"
NAVEGADOR = RAIZ / "skills" / "ler-exames-pelo-chrome" / "SKILL.md"
LAB = RAIZ / "skills" / "ler-exames-pelo-n8n" / "SKILL.md"
JS = {p.name: p.read_text(encoding="utf-8") for p in (RAIZ / "n8n" / "exames").glob("*.js")}


def ler(p):
    return p.read_text(encoding="utf-8")


def secao(texto, titulo):
    """O texto da seção "## <titulo>", até a próxima "## "; "" quando não há."""
    m = re.search(rf"^## {re.escape(titulo)}\n(.*?)(?=^## |\Z)", texto, re.M | re.S)
    return m.group(1) if m else ""


def bloco(texto, linguagem):
    return re.search(rf"```{linguagem}\n(.*?)```", texto, re.S).group(1)


def rodar_js(codigo):
    r = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=60, cwd=RAIZ)
    if r.returncode:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout)


def avisos_do_codigo():
    """Cada aviso que o leitor e a resposta emitem, com "~" no lugar do que varia."""
    inicio = r"avisos\.push\((?=[^;\n]*')|\baviso: (?=')|const semHora = |avisos: \[(?=')"
    achados = []
    for nome in ("ler_laudo.js", "montar_resposta.js"):
        codigo = JS[nome]
        for const in ("JANELA_H", "PENDENTE_DIAS"):  # número fixo: entra no texto do aviso
            valor = re.search(rf"const {const} = (\d+)", JS["montar_resposta.js"]).group(1)
            codigo = codigo.replace(f"' + {const} + '", valor)
        for m in re.finditer(rf"(?:{inicio})(.*?)(?:;\n|;? \}})", codigo, re.S):
            if "l.aviso" not in m.group(1):  # o invólucro "laudo colhido em ...": test_onde_cada_aviso_aparece
                achados.append("~".join(re.findall(r"'([^']*)'", m.group(1))))
    return achados


class FonteUnicaDosExames(unittest.TestCase):
    def test_as_duas_skills_apontam_o_readme(self):
        for p in (NAVEGADOR, LAB):
            with self.subTest(p.parent.name):
                self.assertIn("n8n/exames/README.md", ler(p))

    def test_o_que_e_comum_mora_so_no_readme(self):
        for termo in ("`referencia`", "`ate`", "`coletas`", "36 h", "pdf.js é", "BE-ecf"):
            for p in (NAVEGADOR, LAB):
                with self.subTest(termo=termo, skill=p.parent.name):
                    self.assertNotIn(termo, ler(p))

    def test_definicao_dos_campos_mora_so_na_tabela_do_pedido(self):
        pedido = secao(ler(README), "Pedido")
        for termo in ("Na re-internação, o dia da volta", "`admissao_uti`"):
            with self.subTest(termo=termo, arquivo="README"):
                self.assertIn(termo, pedido)
        for p in (NAVEGADOR, LAB):
            texto = " ".join(ler(p).split())  # a frase pode quebrar de linha
            self.assertIn('`n8n/exames/README.md`, seção "Pedido"', texto)
            for termo in ("re-internação", "`admissao_uti`", "- `nome`:", "- `desde`:", "diz o resto"):
                with self.subTest(termo=termo, skill=p.parent.name):
                    self.assertNotIn(termo, texto)

    def test_cada_skill_diz_quando_como_e_o_que_volta(self):
        for p in (NAVEGADOR, LAB):
            for titulo in ("Quando usar", "Como chamar", "O que volta"):
                with self.subTest(skill=p.parent.name, titulo=titulo):
                    self.assertTrue(secao(ler(p), titulo).strip())
            with self.subTest(skill=p.parent.name, periodo=True):
                self.assertIn("internação atual", secao(ler(p), "O que volta"))

    def test_sem_historico(self):
        for p in (README, NAVEGADOR, LAB):
            with self.subTest(p.name if p == README else p.parent.name):
                self.assertEqual(re.findall(r"\d\d/\d\d/20\d\d|laudos reais|autorizad\w+", ler(p)), [])


class ReadmeBateComOCodigo(unittest.TestCase):
    def test_itens_das_linhas_do_laboratorio(self):
        listas = re.findall(r"^const (?:GASO|OUTROS) = \[(.*?)\]", JS["montar_resposta.js"], re.M)
        listas += re.findall(r"\[((?:'[A-Z]+'(?:, )?)+)\]\.?(?:map|\()", JS["montar_resposta.js"])
        siglas = {s for lista in listas for s in re.findall(r"'([^']+)'", lista)} | {"LEUCO", "SEG", "BAST"}
        self.assertLessEqual({"HB", "UR", "NA", "P", "pO2", "TTPA"}, siglas)  # a leitura do código achou as listas
        volta = secao(ler(README), "O que volta")
        self.assertEqual([s for s in sorted(siglas) if not re.search(rf"(?<![\w-]){re.escape(s)}(?![\w-])", volta)], [])

    def test_campos_da_resposta(self):
        volta = secao(ler(README), "O que volta")
        campos = re.search(r"leito: p\.leito.*?avisos, exames", JS["montar_resposta.js"], re.S).group()
        for campo in ("laboratorio", "coletas", "culturas", "pendentes", "avisos", "exames"):
            self.assertIn(campo, campos)
            with self.subTest(campo):
                self.assertIn(f"`{campo}`", volta)
        self.assertIn("`valores`", volta)

    def test_tabela_cobre_cada_aviso_do_codigo(self):
        avisos = avisos_do_codigo()
        for trecho in ("PDF não lido", "página(s) da busca", "sem Data da Coleta", "sem pO2", "ficou o primeiro",
                       "sem a hora", "há mais de"):  # a leitura do código achou os avisos
            self.assertTrue(any(trecho in a for a in avisos), trecho)
        linhas = [ln.split("|")[1] for ln in secao(ler(README), "Avisos").splitlines() if ln.startswith("| `")]
        formas = [".*".join(re.escape(x.strip()) for x in c.split("…")) for ln in linhas
                  for c in re.findall(r"`([^`]+)`", ln)]
        for aviso in avisos:
            with self.subTest(aviso):
                self.assertTrue(any(re.search(f, aviso) for f in formas))
        for forma in formas:
            with self.subTest(forma=forma):
                self.assertTrue(any(re.search(forma, a) for a in avisos))

    def test_onde_cada_aviso_aparece(self):
        self.assertIn("'laudo colhido em '", JS["montar_resposta.js"])
        self.assertIn("`laudo colhido em …:`", secao(ler(README), "Avisos"))
        self.assertIn("'Avisos gerais: '", JS["navegador.js"])
        volta = secao(ler(README), "O que volta")
        self.assertIn("Avisos gerais", volta)
        self.assertIn("ao lado de `pacientes`", volta)

    def test_serie_de_72_h_tem_um_comando_para_os_dois_leitores(self):
        serie = " ".join(secao(ler(README), "Do leitor ao plantão").split())
        comando = "python3 gerador/labs_72h.py --valores <plantão>/trabalho/labs-site.json --json"
        self.assertEqual(serie.count("--valores"), 1)
        self.assertIn(comando, serie)
        self.assertIn("o JSON do painel do navegador ou a resposta do n8n", serie)
        self.assertNotIn("devolve `{}`", serie)
        for p in (NAVEGADOR, LAB):
            with self.subTest(p.parent.name):
                texto = " ".join(ler(p).split())
                self.assertIn("<plantão>/trabalho/labs-site.json", texto)
                self.assertNotIn("labs_72h.py", texto)  # o comando mora no README
        self.assertNotIn("ler-exames-pelo-chrome", secao(ler(LAB), "O que volta"))

    def test_o_que_a_serie_traz_a_mais_e_a_menos_que_as_linhas(self):
        """A série é a ORDEM do labs_72h.py; as linhas são a tabela de "O que volta"."""
        sys.path.insert(0, str(RAIZ / "gerador"))
        import labs_72h
        nome = {"CA": "cálcio total", "ALB": "albumina", "SEG": "diferencial", "BAST": "diferencial"}
        itens = re.findall(r"^\| (?:Hemograma|Leucograma|Função renal|Eletrólitos|Gasometria.*?|Outros) \| (.*) \|$",
                           secao(ler(README), "O que volta"), re.M)
        linhas = set(re.findall(r"[A-Za-z][\w-]*\d?", re.sub(r"\(.*?\)|com|da mesma coleta| e ", " ", " ".join(itens))))
        serie = {sigla for sigla, _ in labs_72h.ORDEM}
        self.assertLessEqual({"HB", "SEG", "pO2", "D-dímero", "TTPA"}, linhas)  # a leitura da tabela achou os itens
        frase = " ".join(secao(ler(README), "Do leitor ao plantão").split())
        a_mais, a_menos = re.search(r"A série traz também o (.+?); (.+?) ficam só nas linhas do Laboratório\.", frase).groups()
        for texto, siglas in ((a_mais, serie - linhas), (a_menos, linhas - serie)):
            self.assertEqual(set(re.split(r", | e (?:a )?", texto)), {nome.get(s, s) for s in siglas})

    def test_secao_do_briefing_citada_no_codigo_existe(self):
        titulos = set(re.findall(r"^#+ (.+)$", ler(RAIZ / "docs" / "BRIEFING.md"), re.M))
        citadas = {s for codigo in JS.values() for s in re.findall(r'docs/BRIEFING\.md, "([^"]+)"', codigo)}
        self.assertTrue(citadas)
        self.assertEqual(citadas - titulos, set())

    def test_nenhum_documento_manda_montar_valores_a_mao(self):
        for p in (README, NAVEGADOR, LAB, RAIZ / "skills" / "plantao" / "SKILL.md"):
            with self.subTest(p.relative_to(RAIZ).as_posix()):
                self.assertNotRegex(ler(p), r'"valores"|item de `valores`|com o campo `exames`')

    @unittest.skipUnless(shutil.which("node"), "node não instalado")
    def test_resposta_do_n8n_da_a_serie(self):
        """O comando do README, com a resposta que o código monta, traz a série da ficha."""
        resposta = rodar_js(
            "const {montarPaciente} = require('./n8n/exames/montar_resposta.js');"
            "const ref = '2030-01-10T15:00:00.000Z';"
            "const coleta = '2030-01-10T08:40:00.000Z';"
            "console.log(JSON.stringify({referencia: ref, pacientes: [montarPaciente({leito: '09', nome: 'X', desde: "
            "'2030-01-08'}, [{coleta, liberado: coleta, grupo: 'CREATININA', exame: 'CREATININA', sigla: 'CR', "
            "valor: '1,7', chave: 'CREATININA'}], {ref})]}));")
        self.assertEqual(resposta["pacientes"][0]["laboratorio"], ["CR: 1,7 mg/dl"])
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "labs-site.json"
            arquivo.write_text(json.dumps(resposta), encoding="utf-8")
            self.assertEqual(self.serie("--valores", arquivo),
                             {"09": {"lab_titulo": "LABORATÓRIO 10/01", "lab": ["Cr 1,7"]}})

    def test_serie_pela_pasta_dos_laudos(self):
        self.assertIn("python3 gerador/labs_72h.py <pasta dos laudos> --json", secao(ler(README), "Do leitor ao plantão"))
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(RAIZ / "tests" / "fixtures" / "laudo-ficticio.txt", Path(tmp) / "08-laudo.txt")
            saida = self.serie(tmp)
        self.assertEqual(set(saida), {"08"})
        self.assertTrue(saida["08"]["lab"])

    def serie(self, *args):
        r = subprocess.run([sys.executable, "gerador/labs_72h.py", *map(str, args), "--json"], capture_output=True,
                           text=True, timeout=60, cwd=RAIZ, check=True)
        return json.loads(r.stdout)

    def test_laboratorio_anterior_vai_uma_linha_por_argumento(self):
        """O comando do README, com linhas no lugar dos marcadores, traz o anterior de todas elas."""
        comando = re.search(r"python3 gerador/motor/labs\.py laudo\.pdf[^`]*", ler(README)).group()
        args = shlex.split(comando)
        marcadores = args[args.index("--anterior") + 1:]
        linhas = ["PLAQ: 100.000 /mm3", "LEUCO: 10.000 /mm3", "UR: 40 mg/dl"]
        # um marcador só = as linhas todas no mesmo argumento
        anterior = linhas if len(marcadores) == len(linhas) else ["\n".join(linhas)]
        r = subprocess.run([sys.executable, args[1], "tests/fixtures/laudo-ficticio.txt", "--anterior", *anterior],
                           capture_output=True, text=True, timeout=60, cwd=RAIZ)
        for serie in ("PLAQ: 100.000 => 180.000", "LEUCO: 10.000 => 18.400", "UR: 40 => 72"):
            with self.subTest(serie):
                self.assertIn(serie, r.stdout)

    def test_janelas_e_versao(self):
        texto = ler(README)
        for nome, arquivo, forma in (("JANELA_H", "montar_resposta.js", "{} h"),
                                     ("PENDENTE_DIAS", "montar_resposta.js", "{} dias"),
                                     ("PDFJS_VERSAO", "navegador.js", "{}")):
            valor = re.search(rf"const {nome} = '?([\d.]+)", JS[arquivo]).group(1)
            with self.subTest(nome):
                self.assertIn(forma.format(valor), texto)

    def test_caminhos_citados_existem(self):
        for citado in re.findall(r"[\w./-]+\.(?:md|py|js|json|txt)\b", ler(README)):
            if "labs-site" in citado or citado == "pdf.js":  # arquivo que a rodada cria; nome da biblioteca
                continue
            with self.subTest(citado):
                bases = (RAIZ, README.parent, RAIZ / "gerador", RAIZ / "gerador" / "motor")
                self.assertTrue(any((b / citado).is_file() for b in bases))


@unittest.skipUnless(shutil.which("node"), "node não instalado")
class ExemplosDasSkills(unittest.TestCase):
    """O pedido de cada skill, como está escrito, passa na validação do código."""

    def test_trecho_do_navegador_roda(self):
        codigo = ("const NAV = require('./n8n/exames/navegador.js');"
                  "globalThis.window = globalThis; globalThis.document = {createElement: () => ({}), head: "
                  "{appendChild: (s) => { window.PlantaoExames = {rodar: async (p) => "
                  "console.log(JSON.stringify({src: s.src, pedido: NAV.pedidoPacientes(p, '2026-11-29')}))}; s.onload(); }}};"
                  "(async () => {" + bloco(ler(NAVEGADOR), "js") + "})();")
        saida = rodar_js(codigo)
        self.assertRegex(saida["src"], r"@main/n8n/exames/navegador\.js$")
        self.assertEqual([p["leito"] for p in saida["pedido"]], ["02", "03"])
        self.assertEqual(saida["pedido"][0]["desde"], "2026-11-24")  # dia_uti 6 em 29/11: admissão = D1

    def test_corpo_do_curl_passa_no_no_pacientes(self):
        corpo = json.loads(re.search(r"-d '(.*?)'", bloco(ler(LAB), "bash"), re.S).group(1))
        saida = rodar_js("const fluxo = require('./n8n/exames/fluxo-exames-banco-de-resultados.json');"
                         "const no = fluxo.nodes.find((n) => n.name === 'Pacientes').parameters.jsCode;"
                         f"const corpo = {json.dumps(corpo)};"
                         "const $ = () => ({first: () => ({json: {body: corpo}})});"
                         "const $now = {setZone: () => ({toFormat: () => '2026-11-29'})};"
                         "console.log(JSON.stringify(new Function('$', '$now', no)($, $now)));")
        self.assertEqual(saida[0]["json"]["desde"], corpo["pacientes"][0]["desde"])
        fluxo = json.loads(ler(README.parent / "fluxo-exames-banco-de-resultados.json"))
        pedido = next(n for n in fluxo["nodes"] if n["name"] == "Pedido")["parameters"]
        self.assertIn(f"/webhook/{pedido['path']} ", bloco(ler(LAB), "bash"))


if __name__ == "__main__":
    unittest.main()
