# -*- coding: utf-8 -*-
"""Formato das skills: frontmatter, tamanho, caminhos citados e o link em .claude/skills.

Cada verificador recebe o texto e o caminho e devolve a lista do que acertar ("arquivo:linha: o que fazer"). A classe
Verificadores prova cada um com uma skill fictícia certa e uma errada; a classe Skills roda os mesmos verificadores
nas skills do repositório. Rodar: python3 -m unittest discover -s tests -p test_skills.py
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SKILLS = ("plantao", "admissao-uti", "ler-folha-de-controle", "ler-exames-pelo-chrome", "ler-exames-pelo-n8n",
          "interpretar-ecocardiograma", "calcular-hemodinamica", "gravar-no-banco-sasi")
CHAVES = ("name", "description", "license", "compatibility", "metadata", "allowed-tools")  # envio ao claude.ai
MAX_NOME, MAX_DESCRICAO, MAX_CORPO = 64, 1024, 150

EXTENSOES = r"\.(?:md|py|js|ts|tsx|html|sh|ya?ml|json|toml|sql|txt|csv|docx|xlsx|pdf|png|jpe?g)$"
CODIGO_OU_DOC = r"[^.].*\.(?:md|py|js|ts|html|sh|ya?ml)$"  # nome solto: json, txt, docx, pdf... são dado do plantão
DA_SKILL = ("references", "scripts", "assets")
AMOSTRAS = "references/amostras/"  # folhas convertidas de PDF
DA_RODADA = ("saida", "entrada")  # pastas que o gerador cria
GERADOS = ("mensagem.md",)  # nome solto que a rodada cria (gerador/entrega.py); manifest.json já sai pela extensão


def linha_de(texto, pos):
    return texto.count("\n", 0, pos) + 1


def ler_frontmatter(texto):
    """(campos {chave: (linha, valor)}, linhas do corpo, problemas [(linha, o que acertar)]).

    Lê o YAML que o frontmatter usa: valor simples, entre aspas ou em bloco (> e |), sem depender do PyYAML."""
    linhas = texto.splitlines()
    if not linhas or linhas[0] != "---" or "---" not in linhas[1:]:
        return {}, linhas, [(1, "o arquivo começa com o frontmatter entre duas linhas ---")]
    fim = linhas.index("---", 1)
    blocos = []  # [chave, linha, texto na linha da chave, linhas de continuação]
    problemas = []
    for n, ln in enumerate(linhas[1:fim], 2):
        m = re.match(r"([A-Za-z][\w-]*):(?:\s+(.*))?$", ln)
        if m:
            blocos.append([m.group(1), n, (m.group(2) or "").strip(), []])
        elif blocos and (not ln.strip() or ln[0] in " \t"):
            blocos[-1][3].append(ln.strip())
        else:
            problemas.append((n, f"linha fora da forma `chave: valor`: {ln[:60]}"))
    campos = {}
    for chave, n, valor, resto in blocos:
        if valor[:1] in (">", "|"):
            valor = ("\n" if valor[0] == "|" else " ").join(resto).strip()
        else:
            valor = " ".join([valor, *resto]).strip()
            if len(valor) > 1 and valor[0] == valor[-1] == '"':
                valor = valor[1:-1].replace('\\"', '"')
            elif len(valor) > 1 and valor[0] == valor[-1] == "'":
                valor = valor[1:-1].replace("''", "'")
            elif chave != "metadata" and re.search(r":\s|\s#", valor):
                problemas.append((n, f"`{chave}` tem dois-pontos ou # no meio: ponha o valor entre aspas ou em "
                                     "bloco (>)"))
        campos[chave] = (n, valor)
    return campos, linhas[fim + 1:], problemas


def verificar_frontmatter(texto, caminho):
    """name e description na forma do Claude Code e só com as chaves que o envio ao claude.ai aceita."""
    campos, _, problemas = ler_frontmatter(texto)
    if not campos:
        return [f"{caminho}:{n}: {p}" for n, p in problemas]
    for chave, (n, _) in campos.items():
        if chave not in CHAVES:
            problemas.append((n, f"tire a chave `{chave}`: o claude.ai aceita {', '.join(CHAVES)}"))
    pasta = caminho.parent.name
    n, nome = campos.get("name", (1, ""))
    if nome != pasta:
        problemas.append((n, f"`name` é o nome da pasta: {pasta}"))
    elif not re.fullmatch(r"[a-z0-9-]+", nome) or len(nome) > MAX_NOME:
        problemas.append((n, f"`name` com minúsculas, dígitos e hífen, até {MAX_NOME} caracteres"))
    n, descricao = campos.get("description", (1, ""))
    quando = re.search(r"\b[Uu]s(?:e|ar) quando\b", descricao)
    if not descricao:
        problemas.append((n, "falta `description`: o que a skill faz e quando usar"))
    elif not quando:
        problemas.append((n, '`description` diz quando usar com "Use quando ..." (ou "Usar quando ...")'))
    elif len(descricao[:quando.start()].split()) < 3:
        problemas.append((n, '`description` diz primeiro o que a skill faz, e depois "Use quando ..."'))
    if len(descricao) > MAX_DESCRICAO:
        problemas.append((n, f"`description` com {len(descricao)} caracteres: o máximo é {MAX_DESCRICAO}"))
    return [f"{caminho}:{n}: {p}" for n, p in problemas]


def verificar_corpo(texto, caminho):
    """Corpo curto: o SKILL.md roteia e o detalhe mora em references/."""
    corpo = ler_frontmatter(texto)[1]
    if len(corpo) <= MAX_CORPO:
        return []
    return [f"{caminho}: corpo com {len(corpo)} linhas: o máximo é {MAX_CORPO}; leve o detalhe para references/"]


LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?[^)]*\)")


def verificar_links(texto, caminho, raiz):
    """Todo link relativo aponta para um arquivo ou pasta que existe, a partir do arquivo que o escreve."""
    faltas = []
    for m in LINK.finditer(texto):
        alvo = m.group(1).split("#")[0]
        if not alvo or re.match(r"[a-z]+:", alvo):  # âncora da própria página, https:, mailto:
            continue
        if not (caminho.parent / alvo).exists():
            faltas.append(f"{caminho}:{linha_de(texto, m.start())}: o link {alvo} não abre: acerte o caminho")
    return faltas


def nomes_do_repositorio(raiz):
    nomes = set()
    for pasta, pastas, arquivos in os.walk(raiz):
        pastas[:] = [p for p in pastas if p not in (".git", ".claude", "__pycache__", *DA_RODADA)]
        nomes.update(arquivos)
    return nomes


def verificar_caminhos(texto, caminho, raiz):
    """Todo caminho citado (em crase, em bloco de código ou no texto) existe na raiz do repositório, na pasta da skill
    ou na pasta do arquivo; nome solto em crase ("labs.py") existe em algum lugar do repositório. Ficam de fora:
    marcador (<...>, $W, ~), endereço da web e o que a rodada do plantão cria."""
    skill = raiz / "skills" / caminho.relative_to(raiz / "skills").parts[0]
    do_repositorio = {p.name for p in raiz.iterdir()} | {".claude"}
    nomes = None
    faltas = []
    sem_links = LINK.sub(lambda m: " " * len(m.group()), texto)  # link: verificar_links
    codigo = [m.span() for m in re.finditer(r"```.*?```|`[^`\n]+`", sem_links, re.S)]
    for m in re.finditer(r"[^\s`\"'()\[\],;|]+", sem_links):
        citado = m.group().replace("${CLAUDE_SKILL_DIR}/", "").rstrip(".:")
        citado = re.sub(r"(?:#.*|::.*|:\d+(?:-\d+)?)$", "", citado)
        if re.search(r"[<>{}$*~…]|://", citado) or citado.startswith("/"):
            continue
        if "/" in citado:
            primeira = citado.split("/")[0]
            if primeira in DA_RODADA:
                continue
            if primeira not in do_repositorio and primeira not in DA_SKILL and not re.search(EXTENSOES, citado):
                continue  # "mg/dl", "8/8", "N/A"
            existe = any((base / citado).exists() for base in (raiz, skill, caminho.parent))
        elif citado in GERADOS:
            continue
        elif re.fullmatch(CODIGO_OU_DOC, citado) and any(a < m.start() < b for a, b in codigo):
            nomes = nomes_do_repositorio(raiz) if nomes is None else nomes
            existe = citado in nomes
        else:
            continue
        if not existe:
            faltas.append(f"{caminho}:{linha_de(texto, m.start())}: {citado} não existe: acerte ou tire o caminho")
    return faltas


def verificar_referencias_citadas(texto, caminho, raiz):
    """Cada arquivo de references/ é citado no SKILL.md pelo caminho dele; as amostras, também pelo da pasta."""
    pasta = caminho.parent
    faltas = []
    for arq in sorted(p for p in (pasta / "references").rglob("*") if p.is_file()):
        rel = arq.relative_to(pasta).as_posix()
        if rel not in texto and not (rel.startswith(AMOSTRAS) and AMOSTRAS in texto):
            faltas.append(f"{caminho}: cite {rel}: diga o que traz e quando abrir (ou apague o arquivo)")
    return faltas


def verificar_nomes_de_apoio(caminho):
    """Arquivo de apoio com nome em minúsculas e hífen, sem acento e sem número na frente; as amostras ficam de fora."""
    pasta = caminho.parent
    return [f"{arq.relative_to(pasta).as_posix()} em {pasta}: dê o nome que diz o que o arquivo traz, em minúsculas com hífen"
            for sub in DA_SKILL for arq in sorted((pasta / sub).rglob("*"))
            if arq.is_file() and not arq.relative_to(pasta).as_posix().startswith(AMOSTRAS) and arq.suffix != ".pyc"
            and not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*\.[a-z]+", arq.name)]


def verificar_link_do_claude(nome, raiz):
    """.claude/skills/<nome> é um link simbólico relativo para skills/<nome>."""
    link, alvo = raiz / ".claude" / "skills" / nome, f"../../skills/{nome}"
    if not link.is_symlink():
        return [f".claude/skills/{nome}: falta o link: ln -s {alvo} .claude/skills/{nome}"]
    if os.readlink(link) != alvo:
        return [f".claude/skills/{nome}: o link aponta para {os.readlink(link)}: aponte para {alvo}"]
    if not (link / "SKILL.md").is_file():
        return [f".claude/skills/{nome}: o link não chega a um SKILL.md"]
    return []


CERTA = """---
name: exemplo
description: >
  Monta o relatório fictício a partir da folha de exemplo. Use quando chegar uma folha de exemplo
  ou o pedido "monta o relatório".
---

# Exemplo

1. Rodar `python3 gerador/conta.py entrada/ --saida saida/x.json`; o resultado fica em `saida/mensagem.md`.
2. Conta: `python3 ${CLAUDE_SKILL_DIR}/scripts/soma.py --json '<JSON>'` (ou `soma.py`, em `scripts/`).
3. Formato em [o guia](../../docs/GUIA.md#partes) e em `docs/GUIA.md:12`; site em https://exemplo.com/docs/nada.md.
4. `references/mapa.md`: o desenho da folha; abrir quando a coluna for duvidosa. Amostras: `references/amostras/`.
5. O material desce para `~/Downloads/<plantão>/lista.md`, com 1/2 ampola de 8/8 h em mg/dl; o pdf.js lê o laudo.
6. No chat, partir do `mensagem.md`; o inventário da pasta é o `manifest.json`.
"""


class Verificadores(unittest.TestCase):
    """Cada verificador contra uma skill fictícia: a certa passa, a errada diz o arquivo, a linha e o que acertar."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        for arq in ("gerador/conta.py", "docs/GUIA.md", "skills/exemplo/scripts/soma.py",
                    "skills/exemplo/references/mapa.md", "skills/exemplo/references/amostras/folha.md"):
            (self.raiz / arq).parent.mkdir(parents=True, exist_ok=True)
            (self.raiz / arq).write_text("", encoding="utf-8")
        self.skill = self.raiz / "skills" / "exemplo" / "SKILL.md"
        self.skill.write_text(CERTA, encoding="utf-8")

    def acusa(self, problemas, *trechos):
        self.assertEqual(len(problemas), 1, problemas)
        for t in trechos:
            self.assertIn(t, problemas[0])

    def test_skill_certa_passa_em_todos(self):
        self.assertEqual(verificar_frontmatter(CERTA, self.skill), [])
        self.assertEqual(verificar_corpo(CERTA, self.skill), [])
        for verificar in (verificar_links, verificar_caminhos, verificar_referencias_citadas):
            self.assertEqual(verificar(CERTA, self.skill, self.raiz), [], verificar.__name__)

    def test_le_o_frontmatter_como_yaml(self):
        for valor, esperado in (("texto simples", "texto simples"), ('"com: dois-pontos"', "com: dois-pontos"),
                                ("'aspas ''simples'''", "aspas 'simples'"), (">\n  uma\n  duas", "uma duas"),
                                ("|\n  uma\n  duas", "uma\nduas"), ("uma\n  duas", "uma duas")):
            with self.subTest(valor):
                campos, corpo, problemas = ler_frontmatter(f"---\nname: x\ndescription: {valor}\n---\ncorpo\n")
                self.assertEqual((campos["description"], corpo, problemas), ((3, esperado), ["corpo"], []))

    def test_sem_frontmatter(self):
        self.acusa(verificar_frontmatter("# Exemplo\n", self.skill), "SKILL.md:1", "---")

    def test_dois_pontos_sem_aspas(self):
        self.acusa(verificar_frontmatter(CERTA.replace(">\n  Monta", "Regra: monta", 1), self.skill), "SKILL.md:3",
                   "aspas")

    def test_chave_que_o_envio_recusa(self):
        self.acusa(verificar_frontmatter(CERTA.replace("---\n\n", "when_to_use: folha\n---\n\n", 1), self.skill),
                   "SKILL.md:6", "when_to_use")

    def test_nome(self):
        self.acusa(verificar_frontmatter(CERTA.replace("name: exemplo", "name: outra"), self.skill), "SKILL.md:2",
                   "exemplo")
        for nome in ("Exemplo_1", "x" * 65):
            with self.subTest(nome):
                texto = CERTA.replace("name: exemplo", f"name: {nome}")
                self.acusa(verificar_frontmatter(texto, self.raiz / "skills" / nome / "SKILL.md"), "SKILL.md:2")

    def test_nome_ou_descricao_faltando(self):
        self.acusa(verificar_frontmatter(CERTA.replace("name: exemplo\n", ""), self.skill), "name")
        self.acusa(verificar_frontmatter("---\nname: exemplo\n---\ncorpo\n", self.skill), "description")

    def test_descricao_sem_quando_usar(self):
        self.acusa(verificar_frontmatter(CERTA.replace("Use quando", "Serve se"), self.skill), "SKILL.md:3",
                   "Use quando")

    def test_descricao_sem_o_que_faz(self):
        texto = CERTA.replace("Monta o relatório fictício a partir da folha de exemplo. ", "")
        self.acusa(verificar_frontmatter(texto, self.skill), "SKILL.md:3", "o que a skill faz")

    def test_descricao_longa(self):
        self.acusa(verificar_frontmatter(CERTA.replace("Monta", "Monta " + "x" * 1024), self.skill), "SKILL.md:3",
                   "1024")

    def test_corpo_longo(self):
        cab, corpo = CERTA.split("---\n\n", 1)
        no_limite = cab + "---\n" + "linha\n" * 150
        self.assertEqual(verificar_corpo(no_limite, self.skill), [])
        self.acusa(verificar_corpo(no_limite + "linha\n", self.skill), "151", "150", "references/")

    def test_link_quebrado(self):
        self.acusa(verificar_links(CERTA + "\n[mapa](references/outro.md)\n", self.skill, self.raiz), "SKILL.md:17",
                   "references/outro.md")

    def test_caminho_que_nao_existe(self):
        for citado, alvo in (("docs/NADA.md", "docs/NADA.md"), ("references/outro.md", "references/outro.md"),
                             ("skills/outra", "skills/outra"), ("src/lib/conta.ts", "src/lib/conta.ts"),
                             ("${CLAUDE_SKILL_DIR}/scripts/nada.py", "scripts/nada.py"), ("nada.py", "nada.py"),
                             ("mensagens.md", "mensagens.md"), ("db/nada.sql", "db/nada.sql"),
                             ("supabase/migrations/001.sql", "supabase/migrations/001.sql"),
                             *((f"dados/nada.{ext}", f"dados/nada.{ext}")
                               for ext in ("csv", "toml", "png", "jpg", "jpeg", "xlsx")),
                             ("python3 gerador/nada.py x --saida y", "gerador/nada.py")):
            with self.subTest(citado):
                texto = f"{CERTA}\nVer `{citado}`.\n"
                self.acusa(verificar_caminhos(texto, self.skill, self.raiz), "SKILL.md:17", f" {alvo} não existe")

    def test_caminho_em_bloco_de_codigo_e_em_referencia(self):
        mapa = self.skill.parent / "references" / "mapa.md"
        texto = "Conta em `scripts/soma.py`, folha em `amostras/folha.md`.\n\n```bash\npython3 scripts/nada.py\n```\n"
        self.acusa(verificar_caminhos(texto, mapa, self.raiz), "mapa.md:4", "scripts/nada.py")

    def test_referencia_que_o_skill_nao_cita(self):
        self.acusa(verificar_referencias_citadas(CERTA.replace("references/mapa.md", "o mapa"), self.skill, self.raiz),
                   "SKILL.md", "references/mapa.md")

    def test_citar_a_pasta_so_vale_para_as_amostras(self):
        nota = self.skill.parent / "references" / "modelos" / "nota.md"
        nota.parent.mkdir()
        nota.write_text("", encoding="utf-8")
        so_a_pasta = CERTA + "7. Modelos em `references/modelos/`.\n"
        self.acusa(verificar_referencias_citadas(so_a_pasta, self.skill, self.raiz), "references/modelos/nota.md")
        o_arquivo = so_a_pasta + "8. `references/modelos/nota.md`: a nota pronta; abrir ao redigir.\n"
        self.assertEqual(verificar_referencias_citadas(o_arquivo, self.skill, self.raiz), [])

    def test_nome_do_arquivo_de_apoio(self):
        self.assertEqual(verificar_nomes_de_apoio(self.skill), [])
        for nome in ("references/01-mapa.md", "references/Mapa.md", "scripts/soma_tudo.py", "assets/exemplo útil.json"):
            with self.subTest(nome):
                arq = self.skill.parent / nome
                arq.parent.mkdir(exist_ok=True)
                arq.write_text("", encoding="utf-8")
                self.acusa(verificar_nomes_de_apoio(self.skill), nome)
                arq.unlink()

    def test_link_do_claude(self):
        pasta = self.raiz / ".claude" / "skills"
        pasta.mkdir(parents=True)
        self.acusa(verificar_link_do_claude("exemplo", self.raiz), ".claude/skills/exemplo", "ln -s")
        os.symlink(self.skill.parent, pasta / "exemplo")  # absoluto: quebra em outra máquina
        self.acusa(verificar_link_do_claude("exemplo", self.raiz), "../../skills/exemplo")
        (pasta / "exemplo").unlink()
        os.symlink("../../skills/exemplo", pasta / "exemplo")
        self.assertEqual(verificar_link_do_claude("exemplo", self.raiz), [])
        self.skill.unlink()
        self.acusa(verificar_link_do_claude("exemplo", self.raiz), "SKILL.md")


class Skills(unittest.TestCase):
    """As skills do repositório."""

    def conferir(self, verificar):
        for nome in SKILLS:
            with self.subTest(skill=nome):
                problemas = verificar(RAIZ / "skills" / nome / "SKILL.md")
                if problemas:
                    self.fail("\n" + "\n".join(problemas).replace(f"{RAIZ}/", ""))

    def test_as_oito_skills(self):
        self.assertEqual(sorted(p.parent.name for p in (RAIZ / "skills").glob("*/SKILL.md")), sorted(SKILLS))

    def test_frontmatter(self):
        self.conferir(lambda p: verificar_frontmatter(p.read_text(encoding="utf-8"), p))

    def test_corpo_curto(self):
        self.conferir(lambda p: verificar_corpo(p.read_text(encoding="utf-8"), p))

    def test_links_relativos_existem(self):
        self.conferir(lambda p: [x for arq in textos_da_skill(p.parent)
                                 for x in verificar_links(arq.read_text(encoding="utf-8"), arq, RAIZ)])

    def test_caminhos_citados_existem(self):
        self.conferir(lambda p: [x for arq in textos_da_skill(p.parent)
                                 for x in verificar_caminhos(arq.read_text(encoding="utf-8"), arq, RAIZ)])

    def test_cada_referencia_e_citada_no_skill(self):
        self.conferir(lambda p: verificar_referencias_citadas(p.read_text(encoding="utf-8"), p, RAIZ))

    def test_nomes_dos_arquivos_de_apoio(self):
        self.conferir(verificar_nomes_de_apoio)

    def test_links_em_claude_skills(self):
        self.conferir(lambda p: verificar_link_do_claude(p.parent.name, RAIZ))
        self.assertEqual(sorted(p.name for p in (RAIZ / ".claude" / "skills").glob("*")), sorted(SKILLS))

    def test_links_versionados(self):
        def git(*args):
            return subprocess.run(["git", "-C", str(RAIZ), *args], capture_output=True, text=True)
        try:
            r = git("ls-files", "-s", ".claude/skills")
        except OSError:
            self.skipTest("sem git")
        if r.returncode:
            self.skipTest("fora de um repositório git")
        modos = {ln.split("\t")[1]: ln.split()[0] for ln in r.stdout.splitlines()}
        self.assertEqual(modos, {f".claude/skills/{n}": "120000" for n in SKILLS})
        for nome in SKILLS:
            self.assertEqual(git("check-ignore", "-q", "--no-index", f".claude/skills/{nome}").returncode, 1,
                             f".gitignore esconde .claude/skills/{nome}")


def textos_da_skill(pasta):
    """Os .md e .py da skill, sem as amostras (folhas convertidas de PDF)."""
    return sorted(p for p in pasta.rglob("*") if p.suffix in (".md", ".py") and "amostras" not in p.parts)


if __name__ == "__main__":
    unittest.main()
