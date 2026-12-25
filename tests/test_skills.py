# -*- coding: utf-8 -*-
"""Formato das skills: frontmatter, tamanho, caminhos citados, cartão do estágio e o link em .claude/skills.

Cada verificador recebe o texto e o caminho e devolve a lista do que acertar ("arquivo:linha: o que fazer"). A classe
Verificadores prova cada um com uma skill fictícia certa e uma errada; a classe Skills roda os mesmos verificadores
nas skills do repositório. A classe Cartao prova o cartão do estágio com uma skill mínima.
Rodar: python3 -m unittest discover -s tests -p test_skills.py
"""
import glob
import json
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
EXIGIR_DAS_OITO = False  # True: as oito skills no cartão do estágio; False: só a que tem "## Entrada e saída"

MAX_CARTAO = 120
TITULOS, APOIO_DO_CARTAO = ("Entrada e saída", "Passos", "Erros e retomada"), "Arquivos de apoio"
PARTES = ("Entra", "Sai", "Contrato", "Libera")
ESQUEMA = "gerador/contrato/plantao.schema.json"
COMANDO = re.compile(r"(?:python3|node|bash|curl) +\S|(?:await +)?[\w.]+\(")  # no terminal ou na aba do Chrome
PROGRAMA = re.compile(r"(?<![\w./-])(python3|node|bash)(?=[ \t])")
# palavra do terminal: com aspas, com <marcador de várias palavras> ou solta; o operador (&& ; | > 2>&1) encerra
PALAVRA = re.compile(r"""[ \t]+(?!\d+[<>])((?:"[^"\n]*"|'[^'\n]*'|<[^<>\n]+>|[^\s`"'\\;&|()<>])+)""")
# opção que dispensa o arquivo: módulo, código na linha ou entrada padrão
SEM_ARQUIVO = {"python3": re.compile(r"-[a-zA-VYZ]*[cm].*"),
               "node": re.compile(r"-e|-p|-pe|--eval|--print"),
               "bash": re.compile(r"-[a-zA-Z]*[cs][a-zA-Z]*")}
COM_VALOR = {"python3": re.compile(r"-[a-zA-VYZ]*[WX]"),  # a palavra seguinte é o valor da opção
             "node": re.compile(r"-r|--require|--import|-C|--conditions|--test-name-pattern|--test-reporter"),
             "bash": re.compile(r"[-+][a-zA-Z]*[oO]|--rcfile|--init-file")}
CERCA = (r"^[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(?P<cerca>`{3,}(?=[^`\n]*$)|~{3,})"
         r"[^\n]*\n.*?(?:^[ \t]*(?P=cerca)[`~]*[ \t]*$|\Z)")
MESMO_PARAGRAFO = r"\n(?![ \t]*(?:\n|\Z|(?:[-*+]|\d+[.)]|#{1,6})[ \t]|\|[^\n]*\|[ \t]*$|`{3}|~{3}))"
CODIGO = re.compile(rf"{CERCA}|(?<!`)(?P<crase>`+)(?!`)(?:[^\n]|{MESMO_PARAGRAFO})+?(?<!`)(?P=crase)(?!`)", re.S | re.M)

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


def secoes_do_corpo(texto):
    """[(linha, título de nível 2, [(linha, texto)])], sem os blocos de código."""
    corpo = ler_frontmatter(texto)[1]
    secoes, cerca = [], ""
    for n, ln in enumerate(corpo, len(texto.splitlines()) - len(corpo) + 1):
        m = re.match(r"\s*(`{3,}(?=[^`]*$)|~{3,})", ln)
        if cerca:
            cerca = "" if m and m.group(1).startswith(cerca) and ln.strip() == m.group(1) else cerca
        elif m:
            cerca = m.group(1)
        elif titulo := re.match(r" {0,3}##\s+(.*?)\s*$", ln):
            secoes.append((n, titulo.group(1), []))
        elif secoes:
            secoes[-1][2].append((n, ln))
    return secoes


def titulos_do_cartao(texto):
    return [(n, titulo) for n, titulo, _ in secoes_do_corpo(texto)]


def linhas_da_tabela(linhas):
    """[(linha, [células])] da primeira tabela, sem o cabeçalho; vazia quando a seção fica sem tabela."""
    tabela = []
    for n, ln in linhas:
        if ln.lstrip().startswith("|"):
            celulas = re.split(r"(?<!\\)\|", re.sub(r"(?<!\\)\|$", "", ln.strip())[1:])
            tabela.append((n, [c.strip().replace("\\|", "|") for c in celulas]))
        elif tabela:
            break
    com_cabecalho = len(tabela) > 1 and all(re.fullmatch(r":?-+:?", c) for c in tabela[1][1])
    return tabela[2:] if com_cabecalho else []


def em_crase(texto):
    return re.findall(r"`([^`]+)`", texto)


def existe_arquivo(citado, caminho, raiz):
    """Arquivo citado a partir da raiz do repositório ou da pasta da skill."""
    return not citado.startswith("/") and any((base / citado).is_file() for base in (raiz, caminho.parent))


def campos_do_esquema(no):
    """Nome de toda propriedade do esquema, em qualquer nível."""
    if isinstance(no, list):
        return {nome for item in no for nome in campos_do_esquema(item)}
    if not isinstance(no, dict):
        return set()
    propriedades = no.get("properties")
    return ({*propriedades} if isinstance(propriedades, dict) else set()).union(*map(campos_do_esquema, no.values()))


def verificar_titulos(texto, caminho):
    """Os títulos de nível 2 do cartão, na ordem; "Arquivos de apoio" só na skill que tem arquivo de apoio."""
    tem_apoio = any(arq.is_file() and arq.suffix != ".pyc"
                    for sub in DA_SKILL for arq in (caminho.parent / sub).rglob("*"))
    esperados = [*TITULOS, APOIO_DO_CARTAO] if tem_apoio else [*TITULOS]
    titulos = titulos_do_cartao(texto)
    if [t for _, t in titulos] == esperados:
        return []
    fora = [n for (n, t), certo in zip(titulos, [*esperados, *[None] * len(titulos)]) if t != certo]
    n = (fora or [n for n, _ in titulos[-1:]] or [1])[0]
    return [f"{caminho}:{n}: os títulos de nível 2 são, nesta ordem: {', '.join(esperados)}"]


def verificar_entrada_e_saida(linha, linhas, caminho, raiz):
    """A tabela do cartão: o contrato existe, a saída usa os nomes dele e um comando libera."""
    tabela = linhas_da_tabela(linhas)
    if not tabela:
        return [f"{caminho}:{linha}: ponha a tabela de duas colunas com as linhas {', '.join(PARTES)}"]
    for n, celulas in tabela:
        if len(celulas) != 2:
            return [f"{caminho}:{n}: a tabela tem duas colunas: esta linha tem {len(celulas)}"]
    if [celulas[0] for _, celulas in tabela] != [*PARTES]:
        return [f"{caminho}:{tabela[0][0]}: as linhas da tabela são, nesta ordem: {', '.join(PARTES)}"]
    _, (n_sai, (_, sai)), (n_contrato, (_, contrato)), (n_libera, (_, libera)) = tabela
    faltas = []
    if not any(existe_arquivo(c.split("#")[0], caminho, raiz) for c in em_crase(contrato)):
        faltas.append(f"{caminho}:{n_contrato}: Contrato cita, entre crases, o arquivo que define a saída")
    if not any(COMANDO.match(c) for c in em_crase(libera)):
        faltas.append(f"{caminho}:{n_libera}: Libera cita, entre crases, o comando que libera a saída")
    if ESQUEMA in contrato and (raiz / ESQUEMA).is_file():
        campos = campos_do_esquema(json.loads((raiz / ESQUEMA).read_text(encoding="utf-8")))
        faltas += [f"{caminho}:{n_sai}: `{nome}` fica fora de {ESQUEMA}: use o nome do campo no esquema"
                   for nome in em_crase(sai) if nome.split(".")[-1].replace("[]", "") not in campos]
    return faltas


def arquivo_do_comando(programa, resto):
    """O arquivo que o programa roda; None quando roda módulo, código na linha, entrada padrão ou só opções."""
    pos, e_valor = 0, False
    while m := PALAVRA.match(resto, pos):
        pos, palavra = m.end(), re.sub("[\"']", "", m.group(1))
        if e_valor:
            e_valor = False
        elif palavra == "-" or SEM_ARQUIVO[programa].fullmatch(palavra):
            return None
        elif palavra[:1] in ("-", "+"):
            e_valor = bool(COM_VALOR[programa].fullmatch(palavra))
        else:
            return palavra
    return None


def verificar_comandos(texto, caminho, raiz):
    """Todo python3, node e bash em crase ou em bloco de código roda um arquivo que existe."""
    faltas = []
    for trecho in CODIGO.finditer(texto):
        # a linha que continua na seguinte vira uma só, com o mesmo tamanho: a posição segue valendo
        codigo = trecho.group().replace("\\\n", "  ") if trecho["cerca"] else trecho.group().replace("\n", " ")
        for m in PROGRAMA.finditer(codigo):
            alvo = (arquivo_do_comando(m.group(1), codigo[m.end():]) or "").replace("${CLAUDE_SKILL_DIR}/", "")
            if not alvo or re.search(r"[<$]", alvo) or alvo.startswith("~/"):  # marcador, variável, casa
                continue
            nomes = [alvo]
            if "*" in alvo:  # o terminal troca o glob pelos arquivos que casam
                nomes = [nome for base in (raiz, caminho.parent) for nome in glob.glob(alvo, root_dir=base)]
            if not any(existe_arquivo(nome, caminho, raiz) for nome in nomes):
                n = linha_de(texto, trecho.start() + m.start())
                faltas.append(f"{caminho}:{n}: {alvo} não existe: acerte o arquivo do comando")
    return faltas


def verificar_cartao(texto, caminho, raiz):
    """O cartão do estágio: títulos, tabela de entrada e saída, comandos, links, passos, erros, tamanho e gatilho."""
    faltas = verificar_titulos(texto, caminho)
    for n, titulo, linhas in secoes_do_corpo(texto):
        if titulo == "Entrada e saída":
            faltas += verificar_entrada_e_saida(n, linhas, caminho, raiz)
        elif titulo == "Passos" and not any(re.match(r"\d+\. +\S", ln) for _, ln in linhas):
            faltas.append(f"{caminho}:{n}: Passos é uma lista numerada")
        elif titulo == "Erros e retomada" and not linhas_da_tabela(linhas):
            faltas.append(f"{caminho}:{n}: Erros e retomada traz a tabela `código ou aviso` e `o que fazer`")
    faltas += verificar_comandos(texto, caminho, raiz) + verificar_links(texto, caminho, raiz)
    campos, corpo, _ = ler_frontmatter(texto)
    if len(corpo) > MAX_CARTAO:
        faltas.append(f"{caminho}: corpo com {len(corpo)} linhas: o máximo do cartão é {MAX_CARTAO}")
    n, descricao = campos.get("description", (1, ""))
    if "Use quando" not in descricao:
        faltas.append(f'{caminho}:{n}: `description` diz quando usar com "Use quando ..."')
    return faltas


def tem_cartao(texto):
    return TITULOS[0] in [titulo for _, titulo in titulos_do_cartao(texto)]


def cobrar_cartao(texto, caminho, raiz, exigir):
    """Cobra o cartão da skill que tem "## Entrada e saída"; com `exigir`, de toda skill."""
    if tem_cartao(texto):
        return verificar_cartao(texto, caminho, raiz)
    return [f"{caminho}: ponha a skill no cartão do estágio, a partir de ## {TITULOS[0]}"] if exigir else []


def skills_no_cartao(raiz):
    return sorted(p.parent.name for p in (raiz / "skills").glob("*/SKILL.md")
                  if tem_cartao(p.read_text(encoding="utf-8")))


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


CARTAO = """---
name: estagio
description: Transforma a entrada no produto. Use quando chegar uma entrada.
---

# Estágio

Entrega o produto.

## Entrada e saída

| Parte | O que é |
|---|---|
| Entra | `<entrada>` |
| Sai | `bloco.campo`, `lista[].item` e `lista[]` |
| Contrato | `gerador/contrato/plantao.schema.json` |
| Libera | `python3 gerador/conta.py <entrada> \\| tee <saída>`: código 0 |

## Passos

1. Rodar `python3 ${CLAUDE_SKILL_DIR}/scripts/soma.py <entrada>` e `node --test tests/conta.test.js`.
2. Conferir com `python3 -m json.tool <saída>`, `python3 <script>` e `python3 ~/.local/bin/copia.py`:

```bash
## comentário do comando
python3 scripts/soma.py <entrada>
```

## Erros e retomada

| Código ou aviso | O que fazer |
|---|---|
| 2 | Acertar a entrada e rodar de novo. |

## Arquivos de apoio

- [O mapa](references/mapa.md): o desenho da entrada; abrir no passo 1.
"""
APOIO = CARTAO[CARTAO.index("\n## Arquivos de apoio"):]


class Cartao(unittest.TestCase):
    """O cartão do estágio contra uma skill mínima, só com marcadores: a certa passa, a quebrada diz o que acertar."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.skill = self.raiz / "skills" / "estagio" / "SKILL.md"
        esquema = {"properties": {"bloco": {"properties": {"campo": {}}},
                                  "lista": {"items": {"$ref": "#/$defs/linha"}}},
                   "$defs": {"linha": {"anyOf": [{"properties": {"item": {"description": "texto"}}}]}}}
        for arq, conteudo in (("gerador/contrato/plantao.schema.json", json.dumps(esquema)), ("gerador/conta.py", ""),
                              ("tests/conta.test.js", ""), ("skills/estagio/scripts/soma.py", ""),
                              ("skills/estagio/references/mapa.md", ""), ("skills/estagio/SKILL.md", CARTAO)):
            (self.raiz / arq).parent.mkdir(parents=True, exist_ok=True)
            (self.raiz / arq).write_text(conteudo, encoding="utf-8")

    def verificar(self, de="", para="", texto=CARTAO):
        self.assertIn(de, texto)
        return verificar_cartao(texto.replace(de, para, 1) if de else texto, self.skill, self.raiz)

    def acusa(self, problemas, *trechos):
        self.assertEqual(len(problemas), 1, problemas)
        for t in trechos:
            self.assertIn(t, problemas[0])

    def test_cartao_certo_passa_em_todos(self):
        self.assertEqual(self.verificar(), [])
        self.assertEqual(verificar_frontmatter(CARTAO, self.skill), [])
        for verificar in (verificar_links, verificar_caminhos, verificar_referencias_citadas):
            self.assertEqual(verificar(CARTAO, self.skill, self.raiz), [], verificar.__name__)

    def test_titulos_fora_do_bloco_de_codigo(self):
        self.assertEqual(titulos_do_cartao(CARTAO), [(10, "Entrada e saída"), (19, "Passos"),
                                                     (29, "Erros e retomada"), (35, "Arquivos de apoio")])

    def test_titulo_a_mais_faltando_ou_fora_de_ordem(self):
        passos, erros = CARTAO.index("## Passos"), CARTAO.index("## Erros e retomada")
        apoio = CARTAO.index("## Arquivos de apoio")
        trocado = CARTAO[:passos] + CARTAO[erros:apoio] + CARTAO[passos:erros] + CARTAO[apoio:]
        for caso, texto, linha in (("a mais", CARTAO + "\n## Outro\n", 39),
                                   ("com um espaço", CARTAO + "\n ## Outro\n", 39),
                                   ("com três espaços", CARTAO + "\n   ## Outro\n", 39),
                                   ("no meio", CARTAO.replace("## Passos", "## Outro\n\n## Passos"), 19),
                                   ("faltando", CARTAO[:passos] + CARTAO[erros:], 19),
                                   ("fora de ordem", trocado, 19),
                                   ("sem o do apoio", CARTAO.replace(APOIO, ""), 29),
                                   ("nenhum", CARTAO[:CARTAO.index("## Entrada")], 1)):
            with self.subTest(caso):
                self.acusa(self.verificar(texto=texto), f"SKILL.md:{linha}:",
                           "Entrada e saída, Passos, Erros e retomada, Arquivos de apoio")
        self.assertEqual(titulos_do_cartao("# Estágio\n\n    ## bloco de código\n"), [])

    def test_arquivos_de_apoio_so_com_pasta_de_apoio(self):
        sem_apoio = CARTAO.replace(APOIO, "").replace("${CLAUDE_SKILL_DIR}/scripts/soma.py", "gerador/conta.py")
        sem_apoio = sem_apoio.replace("python3 scripts/soma.py", "python3 gerador/conta.py")
        for arq in ("scripts/soma.py", "references/mapa.md"):
            (self.skill.parent / arq).unlink()
        self.assertEqual(self.verificar(texto=sem_apoio), [])
        self.acusa(self.verificar(texto=sem_apoio + "\n## Arquivos de apoio\n"), "SKILL.md:35:")
        for pasta in ("references", "assets", "scripts"):
            with self.subTest(pasta):
                arq = self.skill.parent / pasta / "x.md"
                arq.parent.mkdir(exist_ok=True)
                arq.write_text("", encoding="utf-8")
                self.acusa(self.verificar(texto=sem_apoio), "Arquivos de apoio")
                arq.unlink()

    def test_tabela_de_entrada_e_saida(self):
        tabela = CARTAO[CARTAO.index("| Parte"):CARTAO.index("\n## Passos")]
        self.acusa(self.verificar(tabela, "Entra e sai.\n"), "SKILL.md:10:", "tabela")
        self.acusa(self.verificar("| Entra | `<entrada>` |\n"), "SKILL.md:14:", "Entra, Sai, Contrato, Libera")
        self.acusa(self.verificar("| Entra |", "| Vem |"), "SKILL.md:14:", "Entra, Sai, Contrato, Libera")
        self.acusa(self.verificar("| Entra | `<entrada>` |", "| Entra | `<entrada>` | x |"), "SKILL.md:14:",
                   "duas colunas")
        entra, sai = tabela.splitlines(True)[2:4]
        self.acusa(self.verificar(entra + sai, sai + entra), "SKILL.md:14:", "Entra, Sai, Contrato, Libera")

    def test_contrato_cita_arquivo_que_existe(self):
        contrato = "`gerador/contrato/plantao.schema.json`"
        for errado in ("gerador/contrato/plantao.schema.json", "o esquema", "`gerador/contrato`", "`/etc/hostname`",
                       "`gerador/contrato/*.json`"):
            with self.subTest(errado):
                self.acusa(self.verificar(contrato, errado), "SKILL.md:16:", "Contrato")
        for certo in ("`references/mapa.md`", "`references/mapa.md#campos`", f"`<marcador>` e {contrato}"):
            with self.subTest(certo):
                self.assertEqual(self.verificar(contrato, certo), [])

    def test_libera_cita_comando(self):
        comando = "`python3 gerador/conta.py <entrada> \\| tee <saída>`: código 0"
        for errado in ("código 0", "código `0`", "`avisos` vazia", "python3 gerador/conta.py", "`python3`"):
            with self.subTest(errado):
                self.acusa(self.verificar(comando, errado), "SKILL.md:17:", "Libera")
        for certo in ("`node tests/conta.test.js`: 0", "`curl <endereço>`: 200",
                      "`await Leitor.rodar(<pedido>)`: `ok`"):
            with self.subTest(certo):
                self.assertEqual(self.verificar(comando, certo), [])

    def test_comando_aponta_para_arquivo_que_existe(self):
        for comando, alvo in (("python3 gerador/nada.py <entrada>", "gerador/nada.py"), ("node nada.js", "nada.js"),
                              ("bash scripts/nada", "scripts/nada"), ("python3 -B gerador/nada.py", "gerador/nada.py"),
                              ("node --test tests/nada.test.js", "tests/nada.test.js"),
                              ("python3 gerador", "gerador"),
                              ("cd <pasta> && python3 '${CLAUDE_SKILL_DIR}/scripts/nada.py'", "scripts/nada.py")):
            with self.subTest(comando):
                self.acusa(self.verificar("código 0 |", f"código 0; `{comando}` |"), "SKILL.md:17:",
                           f" {alvo} não existe")
        self.acusa(self.verificar("\npython3 scripts/soma.py", "\npython3 scripts/nada.py"), "SKILL.md:26:",
                   "scripts/nada.py não existe")

    def test_comando_com_glob_entrada_padrao_ou_variavel(self):
        for comando in ("node --test tests/*.test.js", "python3 scripts/*.py", "python3 - <<'EOF'", "python3 -B -",
                        'python3 "$W/x.py"', "python3 $SKILL_DIR/x.py", "bash ${PASTA}/*.sh"):
            with self.subTest(comando):
                self.assertEqual(self.verificar("código 0 |", f"código 0; `{comando}` |"), [])
        for alvo in ("tests/*.spec.js", "gerador/contrat*", "/etc/host*"):  # nada, só pasta, fora do repositório
            with self.subTest(alvo):
                self.acusa(self.verificar("código 0 |", f"código 0; `node {alvo}` |"), "SKILL.md:17:",
                           f" {alvo} não existe")

    def test_comando_sem_arquivo(self):
        for comando in ("node --test", "node --test && <comando>", "node --test; <comando>", "node --test 2>&1",
                        "node --test > <saída>", "node --test \\| tee <saída>", "python3 --version", "python3 <<'EOF'",
                        "bash -lc 'ls <pasta>'", "bash -euo pipefail -c 'ls <pasta>'", "bash -s", "python3 -Bc 'x = 1'",
                        "python3 -W ignore -m json.tool <saída>", "node -pe '1 + 1'", "node --eval '1 + 1'"):
            with self.subTest(comando):
                self.assertEqual(self.verificar("código 0 |", f"código 0; `{comando}` |"), [])

    def test_comando_com_opcao_de_valor(self):
        for opcoes, certo, errado in (("python3 -W ignore", "gerador/conta.py", "gerador/nada.py"),
                                      ("python3 -B -X dev", "gerador/conta.py", "gerador/nada.py"),
                                      ("python3 -W <regra do aviso>", "gerador/conta.py", "gerador/nada.py"),
                                      ("bash -o pipefail", "scripts/soma.py", "scripts/nada.sh"),
                                      ("bash -euo pipefail", "scripts/soma.py", "scripts/nada.sh"),
                                      ("bash -e", "scripts/soma.py", "scripts/nada.sh"),
                                      ("node --require ./<módulo>", "tests/conta.test.js", "tests/nada.js"),
                                      ("node -r <módulo> --test", "tests/conta.test.js", "tests/nada.js"),
                                      ("node --test &&  python3", "gerador/conta.py", "gerador/nada.py"),
                                      ("bash -lc 'cd <pasta>; python3", "gerador/conta.py'", "gerador/nada.py'")):
            with self.subTest(opcoes):
                self.assertEqual(self.verificar("código 0 |", f"código 0; `{opcoes} {certo}` |"), [])
                self.acusa(self.verificar("código 0 |", f"código 0; `{opcoes} {errado}` |"), "SKILL.md:17:",
                           f" {errado.rstrip(chr(39))} não existe")

    def test_comando_em_crase_partida_em_duas_linhas(self):
        certo = "`python3 gerador/conta.py\n   <entrada>`"
        for texto, linha in ((f"3. Rodar {certo} e `python3 gerador/nada.py`.", 29),
                             ("3. Rodar `python3\n   gerador/nada.py <entrada>`.", 28),
                             ("3. Rodar ``python3 gerador/nada.py``.", 28),
                             ("3. Uma crase ` solta.\n4. Rodar `python3 gerador/nada.py`.", 29),
                             ("3. Uma crase ` solta.\n\n   Rodar `python3 gerador/nada.py`.", 30)):
            with self.subTest(texto):
                self.acusa(self.verificar("\n## Erros", f"{texto}\n\n## Erros"), f"SKILL.md:{linha}:",
                           "gerador/nada.py não existe")
        self.assertEqual(self.verificar("\n## Erros", f"3. Rodar {certo}.\n\n## Erros"), [])

    def test_comando_em_bloco_de_codigo(self):
        for antes, depois in (("~~~bash\n", "\n~~~"), ("~~~~\n~~~\n", "\n~~~~"), ("   ```bash\n", "\n   ```"),
                              ("3. ```bash\n", "\n   ```"), ("````\n```\n", "\n````"),
                              ("~~~\nnode --test\n", "\n~~~"), ("~~~\npython3 \\\n  -B \\\n", "\n~~~")):
            for arquivo, faltas in (("gerador/conta.py", 0), ("gerador/nada.py", 1)):
                with self.subTest(antes, arquivo=arquivo):
                    comando = f"  {arquivo}" if "\\" in antes else f"python3 {arquivo}"
                    texto = f"{antes}{comando}{depois}\n\nVer `<saída>`.\n"
                    problemas = verificar_comandos(texto, self.skill, self.raiz)
                    self.assertEqual(len(problemas), faltas, problemas)

    def test_link_que_nao_abre(self):
        self.acusa(self.verificar("references/mapa.md", "references/outro.md"), "SKILL.md:37:", "references/outro.md")

    def test_passos_numerados(self):
        texto = CARTAO.replace("1. Rodar", "- Rodar").replace("2. Conferir", "- Conferir")
        self.acusa(self.verificar(texto=texto), "SKILL.md:19:", "Passos")

    def test_tabela_de_erros(self):
        linha = "| 2 | Acertar a entrada e rodar de novo. |\n"
        self.acusa(self.verificar(linha), "SKILL.md:29:", "Erros e retomada")
        self.acusa(self.verificar("| Código ou aviso | O que fazer |\n|---|---|\n" + linha, "Rodar de novo.\n"),
                   "SKILL.md:29:", "Erros e retomada")

    def test_corpo_ate_120_linhas(self):
        falta = 120 - len(ler_frontmatter(CARTAO)[1])
        self.assertEqual(self.verificar(texto=CARTAO + "linha\n" * falta), [])
        self.acusa(self.verificar(texto=CARTAO + "linha\n" * (falta + 1)), "121", "120")

    def test_sai_so_com_campo_do_esquema(self):
        for nome in ("campos", "bloco.campos", "lista[].campo_novo", "description", "linha", "lista[]."):
            with self.subTest(nome):
                self.acusa(self.verificar("`bloco.campo`", f"`{nome}`"), "SKILL.md:15:", f"`{nome}`")
        outro = CARTAO.replace("`gerador/contrato/plantao.schema.json`", "`references/mapa.md`")
        self.assertEqual(self.verificar("`bloco.campo`", "`campo_do_mapa`", outro), [])

    def test_le_os_campos_do_esquema_do_plantao(self):
        campos = campos_do_esquema(json.loads((RAIZ / ESQUEMA).read_text(encoding="utf-8")))
        self.assertLessEqual({"leitos", "laboratorio", "ficha", "lab", "troca"}, campos)
        self.assertFalse({"$ref", "type", "properties", "preenchido"} & campos)

    def test_description_com_use_quando(self):
        self.acusa(self.verificar("Use quando", "Usar quando"), "SKILL.md:3:", "Use quando")
        self.assertEqual(self.verificar("description: Transforma a entrada no produto. Use quando",
                                        "description: >\n  Transforma a entrada no produto. Use\n  quando"), [])

    def test_cobranca_com_e_sem_exigir_das_oito(self):
        sem_cartao = CARTAO.replace("## Entrada e saída", "## Outro")
        no_bloco = f"{CARTAO[:CARTAO.index('## Entrada')]}```\n## Entrada e saída\n```\n"
        for texto in (sem_cartao, no_bloco):
            self.assertEqual(cobrar_cartao(texto, self.skill, self.raiz, exigir=False), [])
            self.acusa(cobrar_cartao(texto, self.skill, self.raiz, exigir=True), "SKILL.md", "## Entrada e saída")
        for exigir in (False, True):
            with self.subTest(exigir=exigir):
                self.assertEqual(cobrar_cartao(CARTAO, self.skill, self.raiz, exigir), [])
                self.acusa(cobrar_cartao(CARTAO.replace("1. Rodar", "Rodar").replace("2. Conferir", "Conferir"),
                                         self.skill, self.raiz, exigir), "Passos")

    def test_lista_as_skills_no_cartao(self):
        outra = self.raiz / "skills" / "outra" / "SKILL.md"
        outra.parent.mkdir()
        outra.write_text(CERTA, encoding="utf-8")
        self.assertEqual(skills_no_cartao(self.raiz), ["estagio"])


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

    def test_cartao_do_estagio(self):
        self.conferir(lambda p: cobrar_cartao(p.read_text(encoding="utf-8"), p, RAIZ, EXIGIR_DAS_OITO))

    def test_quantas_ja_estao_no_cartao(self):
        nomes = skills_no_cartao(RAIZ)
        print(f"\ncartão do estágio: {len(nomes)} de {len(SKILLS)} skills ({', '.join(nomes) or 'nenhuma'})")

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
