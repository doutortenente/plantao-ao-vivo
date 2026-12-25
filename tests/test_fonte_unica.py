# -*- coding: utf-8 -*-
"""Uma regra, um arquivo: o formato da evolução e os limiares dos sinais vitais moram em docs/BRIEFING.md.

Cada verificador recebe o texto e o caminho e devolve a lista do que acertar ("arquivo:linha: o que fazer"). A classe
Verificadores prova cada um com um documento fictício certo e um errado; a classe FonteUnica roda os mesmos
verificadores nos .md do repositório. Rodar: python3 -m unittest discover -s tests -p test_fonte_unica.py
"""
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador" / "motor"))
import evolucao as motor  # noqa: E402

BRIEFING = Path("docs/BRIEFING.md")
GUIA_DO_CONTRATO = Path("gerador/schema-plantao.md")  # cita título e limiar como nome de campo e valor de exemplo
HISTORICO = (Path("docs/DECISOES.md"), Path("docs/PENDENTE.md"))
# títulos que o motor imprime ("Terapias vigentes:" segue no TITULOS só como entrada do JSON: saiu da evolução)
TITULOS = [t for chave, t in motor.TITULOS.items() if chave != "terapias"]


def linha_de(texto, pos):
    return texto.count("\n", 0, pos) + 1


def achados(padroes, texto, caminho):
    """Uma linha por achado, na ordem do texto. padroes: [(expressão, o que acertar, com {} no lugar do achado)]."""
    todos = [(m.start(), diz.format(" ".join(m.group().split())))
             for padrao, diz in padroes for m in re.finditer(padrao, texto, re.M)]
    return [f"{caminho}:{linha_de(texto, pos)}: {diz}" for pos, diz in sorted(todos)]


def verificar_titulos(texto, caminho):
    """Título de seção da evolução: só o BRIEFING escreve; os outros apontam para ele."""
    diz = "título de seção da evolução ({}): tire e aponte docs/BRIEFING.md"
    titulos = r"Sinais [Vv]itais \+ [Bb]alanço|Evolução / Eventos|Impressão / Problemas [Aa]tivos|" \
              r"Plano [Tt]erapêutico e [Cc]ondutas|Exames [Cc]omplementares:|\bDispositivos:"
    return achados([(titulos, diz)], texto, caminho)


def _limiares():
    """(vital, sinal, número em expressão que aceita vírgula ou ponto, texto do limiar) de cada limiar do motor."""
    return [(vital, rotulo.split()[0], rotulo.split()[1].replace(",", "[,.]"), f"{vital} {rotulo}")
            for vital, regras in motor.LIMIARES.items() for _, _, rotulo in regras]


def verificar_limiares(texto, caminho):
    """Limiar de sinal vital, como "PAS < 90" ou como flag "[Nx < 90]" ou "(Nx < 90)": só o BRIEFING escreve."""
    diz = "limiar do motor ({}): tire o número e aponte docs/BRIEFING.md"
    fim = r"(?!\d|[,.]\d)"
    com_nome = "|".join(rf"{v}[\s`|:*]*{op}\s*{n}{fim}" for v, op, n, _ in _limiares())
    flags = "|".join(sorted({rf"{op}\s*{n}{fim}" for _, op, n, _ in _limiares()}))
    return achados([(rf"(?i:\b(?:{com_nome}))", diz), (rf"[\[(]\s*(?:N|<N>|\d+)x\s*(?:{flags})[\])]?", diz)], texto, caminho)


# `carregar() -> dict`: anotação de tipo, com o nome colado no parêntese e o tipo começando por letra
ANOTACAO = re.compile(r"`[A-Za-z_][\w.]*\([^()`\n]*\) -> [A-Za-z_][\w.\[\], |]*`")


def verificar_formato_antigo(texto, caminho):
    """Formas que saíram da evolução."""
    # sem aspas: no começo da linha ou da célula (depois de marcador, número, caixa ou ênfase), no título, ou com
    # dois-pontos ou "por sistema" depois
    terapias = r"(?i:(?:^|\|)(?:[ \t>#*+_`-]|[0-9a-z]{1,2}[.)]|\[[ x]\])*Terapias vigentes|" \
               r"^[ \t>]*#[^\n]*(?<![\"“])\bTerapias vigentes|" \
               r"Terapias vigentes[*`]*(?::|[\s(—–-]+por sistema))"
    faltas = achados([
        (terapias, 'a evolução não tem a seção Terapias vigentes: tire; para dizer que fica de fora, o nome vai entre '
                   'aspas, "Terapias vigentes"'),
        (r"(?<!-)->", "série com {}: a série usa =>"),
        (r"\b(?:6|[Ss]eis)\s+seções\b", "{}: a evolução tem as doze partes do docs/BRIEFING.md"),
        (r"LEITO\s+(?:XX|\d\d)\s*—", "cabeçalho antigo ({}): a linha do paciente é <LL> - <NOME>"),
    ], ANOTACAO.sub(lambda m: " " * len(m.group()), texto), caminho)
    if "prescricao" not in caminho.name:  # os 7 blocos por sistema são da prescrição ordenada
        linhas = [""] + texto.splitlines()
        for m in re.finditer(r"\b(?:7|[Ss]ete)\s+blocos\b", texto):
            n = linha_de(texto, m.start())
            if "prescri" not in (linhas[n - 1] + linhas[n]).lower():
                faltas.append(f"{caminho}:{n}: {m.group()}: a evolução tem as doze partes do docs/BRIEFING.md")
    return faltas


def verificar_guia(texto, caminho):
    """O guia do contrato diz o que o JSON leva; a forma da linha que sai é do BRIEFING, e a da ficha-cola é do
    docs/formato-entrega.md."""
    diz = "forma do texto que sai ({}): tire e aponte a parte do docs/BRIEFING.md"
    return achados([(r"-- [A-ZÀ-Ú]\w+:|\bPeso: \d|\bApenas\b|sem\s+vazão\s+na\s+folha|=\s*D[01]\b|D0\b|sai \"Não\.\""
                     r"|uma ordem por linha|na linha da diurese|última linha do laboratório"
                     r"|sai\s+como\s+está\s+escrita|KDIGO\s+pelo\s+débito\s+também|débito\s+fica\s+sem\s+conta|põe\s+no\s+título"
                     r"|\bGaso\s+(?:arterial|venosa)\s+\(|\banterior\s*=>\s*atual", diz),
                    (r"·\s*\d+(?:,\d+)? ml/h\s*·|\b3 a 7\b|somadas\s+em\s+Diurese|\bem\s+Evac\.",
                     "forma da ficha-cola ({}): tire e aponte docs/formato-entrega.md")], texto, caminho)


def verificar_briefing_titulos(texto, caminho):
    """Cada título que o motor imprime está escrito igual no BRIEFING."""
    return [f'{caminho}: falta o título "{t}", como o motor imprime (motor.TITULOS)' for t in TITULOS if t not in texto]


def verificar_briefing_limiares(texto, caminho):
    """Cada limiar do motor está na linha do sinal vital dele."""
    return [f"{caminho}: falta o limiar {diz} (motor.LIMIARES), na linha do {v}" for v, op, n, diz in _limiares()
            if not re.search(rf"(?i)\b{v}\b[^\n]*?{op}\s*`?\s*{n}(?!\d|[,.]\d)", texto)]


PARTES = (("linha do paciente e título", r"<LL> - <NOME>\s+EVOLUÇÃO <", '"<LL> - <NOME>" e, embaixo, "EVOLUÇÃO <...>"'),
          ("abertura", r"Paciente de <", '"Paciente de <idade> anos, ..."'),
          ("antecedentes", r"Alergias:", '"Alergias:"'),
          ("dispositivos", r"Dispositivos:", '"Dispositivos:"'),
          ("uso", r"\bUso:", '"Uso:"'),
          ("exames complementares", r"Exames Complementares:", '"Exames Complementares:"'),
          ("sinais vitais", r"Sinais vitais \+ balanço", '"Sinais vitais + balanço <janela>:"'),
          ("laboratório", r"Laboratório:", '"Laboratório:"'),
          ("exame físico", r"Exame físico:", '"Exame físico:"'),
          ("eventos", r"Evolução / Eventos 24 h:", '"Evolução / Eventos 24 h:"'),
          ("impressão", r"Impressão / Problemas ativos:", '"Impressão / Problemas ativos:"'),
          ("plano", r"Plano terapêutico e Condutas:", '"Plano terapêutico e Condutas:"'))


def verificar_briefing_ordem(texto, caminho):
    """O modelo traz as doze partes, cada uma depois da anterior."""
    faltas, pos = [], 0
    for n, (nome, padrao, escrita) in enumerate(PARTES, 1):
        m = re.compile(padrao).search(texto, pos)
        if m:
            pos = m.end()
            continue
        antes = re.search(padrao, texto)
        if antes:
            faltas.append(f"{caminho}:{linha_de(texto, antes.start())}: a parte {n} ({nome}) vem antes da parte "
                          f"{n - 1} ({PARTES[n - 2][0]}): siga a ordem das doze partes")
        else:
            faltas.append(f"{caminho}: falta a parte {n} ({nome}): escreva {escrita}")
    return faltas


MODELO = """# Formato

<LL> - <NOME>
EVOLUÇÃO <DIURNA|NOTURNA> UTI <n> <dd/mm/aa>
Paciente de <idade> anos, em <N>º dia de internação em UTI por quadro de:
Alergias: <Nega | agentes>
Dispositivos:
Uso:
Exames Complementares:
Sinais vitais + balanço <janela>:
PAS: <máx> - <mín> mmHg [<N>x < 90] · PAD [<N>x < 50] · PAM [<N>x < 65]
| FC | > 100 |
| FR | > 20 |
SpO2 < 92, TAX < 35,5 e > 37,8, Dx > 180 e < 70.
Laboratório:
Exame físico:
Evolução / Eventos 24 h:
Impressão / Problemas ativos:
Plano terapêutico e Condutas:

Fora: "Terapias vigentes", "Ingesta hídrica".
"""
APONTA = """# Skill fictícia

O formato do texto e os limiares moram em `docs/BRIEFING.md`; fora da evolução: "Terapias vigentes".
Série de creatinina: 1,3 => 1,7. Prescrição em 7 blocos por sistema.
Meta: PAM >= 65 mmHg; bolus se FC > 130.
A folha traz sinais vitais + balanço; dispositivos: um por linha.
Caixa `LEITO XX` da ficha. Flag em negrito: `[<N>x < <limite>]`. <!-- nota -->
`carregar() -> dict` lê o esquema e `cabecalho(leito, meta) -> tuple[str, str]` escreve o título.
PAM < 650, VCI > 20 mm e hemodiálise (3x por semana) não são limiar.

## O que fica fora: "Terapias vigentes"

| Fora | Onde fica |
|---|---|
| "Terapias vigentes" | ficha-cola |

- [ ] "Terapias vigentes" fora do texto
"""
DOC = Path("docs/ficticio.md")


class Verificadores(unittest.TestCase):
    """Cada verificador contra um documento fictício: o certo passa, o errado diz o arquivo, a linha e o que acertar."""

    def acusa(self, verificar, trecho, *esperados):
        problemas = verificar(APONTA + trecho + "\n", DOC)
        self.assertEqual(len(problemas), 1, problemas)
        for e in (f"{DOC}:{APONTA.count(chr(10)) + 1 + trecho.count(chr(10))}: ", *esperados):
            self.assertIn(e, problemas[0])

    def test_documento_que_aponta_o_briefing_passa(self):
        for verificar in (verificar_titulos, verificar_limiares, verificar_formato_antigo):
            self.assertEqual(verificar(APONTA, DOC), [], verificar.__name__)

    def test_briefing_certo_passa(self):
        for verificar in (verificar_briefing_titulos, verificar_briefing_limiares, verificar_briefing_ordem,
                          verificar_formato_antigo):
            self.assertEqual(verificar(MODELO, BRIEFING), [], verificar.__name__)

    def test_titulo_de_secao_repetido(self):
        for titulo in ("## Sinais vitais + balanço 24 h", "Sinais Vitais + Balanço", "4. Evolução / Eventos 24 h",
                       "Impressão / Problemas ativos (sem setas)", "Plano terapêutico e Condutas:",
                       "Exames Complementares:", "Dispositivos:"):
            with self.subTest(titulo):
                self.acusa(verificar_titulos, titulo, "docs/BRIEFING.md")

    def test_limiar_repetido(self):
        for limiar in ("PAS<90", "| PAM | `[Nx < 65]` |", "FC > 100", "SpO2 < 92%", "TAX > 37,8", "TAX < 35.5", "DX<70",
                       "SpO2: 98 - 91 % [1x < 92]", "[<N>x > 20]", "SpO2: 98 - 91 % (1x < 92)", "(Nx > 37,8)",
                       "PAS: < 90", "**PAS** < 90", "**FC:** > 100"):
            with self.subTest(limiar):
                self.acusa(verificar_limiares, limiar, "docs/BRIEFING.md")

    def test_formato_antigo(self):
        for trecho, diz in (("3. Terapias vigentes", "Terapias vigentes"), ("`Terapias vigentes:`", "aspas"),
                            ("LEITO 02: Terapias vigentes por sistema", "Terapias vigentes"),
                            ("TERAPIAS VIGENTES:", "Terapias vigentes"), ("Terapias vigentes", "aspas"),
                            ("## MÓDULO B — TERAPIAS VIGENTES POR SISTEMA", "Terapias vigentes"),
                            ("**Terapias vigentes** (só o delta)", "aspas"), ("| Terapias vigentes | x |", "aspas"),
                            ("| 4 | **Terapias vigentes** | x |", "aspas"), ("3) Terapias vigentes", "aspas"),
                            ("**3. Terapias vigentes** do dia", "aspas"), ("- [ ] Terapias vigentes", "aspas"),
                            ("> - [x] Terapias vigentes", "aspas"), ("a) Terapias vigentes", "aspas"),
                            ("+ Terapias vigentes", "aspas"), ("Terapias vigentes, uma por linha", "aspas"),
                            ("CR 1,3 (10/12) -> 1,7 (11/12)", "=>"), ("`CR(10/12) -> 1,7`", "=>"),
                            ("`Uso (dose) -> nome`", "=>"), ("UR: 44 -> 50 mg/dl", "=>"),
                            ("séries separadas por ` -> `", "=>"),
                            ("Evolução em 7 blocos", "7 blocos"), ("só os **sete blocos** do dia", "sete blocos"),
                            ("Entram as 6 seções", "6 seções"), ("LEITO XX — NOME", "<LL> - <NOME>"),
                            ("LEITO 04 — FULANO, 80M", "<LL> - <NOME>")):
            with self.subTest(trecho):
                self.acusa(verificar_formato_antigo, trecho, diz)
        quebrado = verificar_formato_antigo("Entram só as 6\nseções acima.\n", DOC)
        self.assertEqual(len(quebrado), 1, quebrado)

    def test_sete_blocos_da_prescricao_passam(self):
        for texto, caminho in (("Prescrição do dia,\nem 7 blocos por sistema.\n", DOC),
                               ("## 7 blocos canônicos\n", Path("references/prescricao-ordenada.md"))):
            with self.subTest(texto):
                self.assertEqual(verificar_formato_antigo(texto, caminho), [])

    def test_guia_do_contrato(self):
        self.assertEqual(verificar_guia(APONTA + "`(I: 30/12)`: o motor põe o D (BRIEFING, parte 5).\n", DOC), [])
        for trecho in ("`-- Noradrenalina: 0 => 0,08 mcg/kg/min`", "(`Peso: 70 kg | Altura: 172 cm`)", "sai \"Apenas\"",
                       "sem vazão\nna folha", "início = D0", "`admissao_uti` = D1", "[] sai \"Não.\".",
                       "uma ordem por linha (\"- …;\")", "a `janela` sai como está escrita",
                       "Em diálise, o KDIGO pelo débito também.", "O\ndébito fica sem conta, com aviso",
                       "põe no título a que a folha cobre", "`Gaso arterial (01/01 05:40): …`", "anterior => atual"):
            with self.subTest(trecho):
                self.assertEqual(len(verificar_guia(APONTA + trecho + "\n", DOC)), 1)

    def test_guia_com_o_formato_da_ficha(self):
        self.assertEqual(verificar_guia(APONTA + "`vigiar`: uma linha cada (docs/formato-entrega.md, Coluna 3).\n", DOC), [])
        for trecho in ("`Hyponor 16 mg/250 ml · 3 ml/h · 0,05 mcg/kg/min`", "PENDÊNCIAS: 3 a 7, uma linha cada",
                       "as de\ndiurese, somadas em Diurese", "as fecais, em Evac."):
            with self.subTest(trecho):
                [falta] = verificar_guia(APONTA + trecho + "\n", DOC)
                self.assertIn("docs/formato-entrega.md", falta)

    def test_briefing_sem_um_titulo(self):
        problemas = verificar_briefing_titulos(MODELO.replace("Uso:\n", ""), BRIEFING)
        self.assertEqual(len(problemas), 1, problemas)
        self.assertIn("Uso:", problemas[0])

    def test_briefing_sem_um_limiar(self):
        for tirar, vital in ((" [<N>x < 90]", "PAS < 90"), (" e < 70", "Dx < 70"), ("| FR | > 20 |", "FR > 20")):
            with self.subTest(vital):
                problemas = verificar_briefing_limiares(MODELO.replace(tirar, ""), BRIEFING)
                self.assertEqual(len(problemas), 1, problemas)
                self.assertIn(vital, problemas[0])

    def test_briefing_com_parte_faltando_ou_fora_da_ordem(self):
        falta = verificar_briefing_ordem(MODELO.replace("Alergias: <Nega | agentes>\n", ""), BRIEFING)
        self.assertEqual(len(falta), 1, falta)
        self.assertIn("falta a parte 3", falta[0])
        self.assertIn("Alergias:", falta[0])
        trocada = MODELO.replace("Uso:\n", "").replace("Dispositivos:\n", "Uso:\nDispositivos:\n")
        ordem = verificar_briefing_ordem(trocada, BRIEFING)
        self.assertEqual(len(ordem), 1, ordem)
        self.assertIn(f"{BRIEFING}:7: ", ordem[0])
        self.assertIn("parte 5", ordem[0])


def documentos():
    """Os .md de regra: fora o histórico, os planos e as amostras (folhas convertidas de PDF)."""
    fora = {".git", ".claude", "amostras", "saida", "entrada", "node_modules"}
    todos = (p.relative_to(RAIZ) for p in RAIZ.rglob("*.md"))
    return sorted(p for p in todos if not fora & set(p.parts) and p not in HISTORICO
                  and p.parts[:2] != ("docs", "superpowers"))


class FonteUnica(unittest.TestCase):
    """Os documentos do repositório."""

    def conferir(self, verificar, caminhos):
        for p in caminhos:
            with self.subTest(arquivo=str(p)):
                problemas = verificar((RAIZ / p).read_text(encoding="utf-8"), p)
                if problemas:
                    self.fail("\n" + "\n".join(problemas))

    def test_a_lista_de_documentos(self):
        lista = documentos()
        for p in (BRIEFING, GUIA_DO_CONTRATO, Path("CLAUDE.md"), Path("skills/plantao/SKILL.md")):
            self.assertIn(p, lista)

    def test_titulos_so_no_briefing(self):
        self.conferir(verificar_titulos, [p for p in documentos() if p not in (BRIEFING, GUIA_DO_CONTRATO)])

    def test_limiares_so_no_briefing(self):
        self.conferir(verificar_limiares, [p for p in documentos() if p not in (BRIEFING, GUIA_DO_CONTRATO)])

    def test_nenhum_documento_ensina_o_formato_antigo(self):
        self.conferir(verificar_formato_antigo, documentos())

    def test_guia_do_contrato_so_diz_o_que_o_json_leva(self):
        self.conferir(verificar_guia, [GUIA_DO_CONTRATO, Path("gerador/contrato/plantao.schema.json")])

    def test_briefing_tem_os_titulos_do_motor(self):
        self.conferir(verificar_briefing_titulos, [BRIEFING])

    def test_briefing_tem_os_limiares_do_motor(self):
        self.conferir(verificar_briefing_limiares, [BRIEFING])

    def test_briefing_tem_as_doze_partes_na_ordem(self):
        self.conferir(verificar_briefing_ordem, [BRIEFING])


if __name__ == "__main__":
    unittest.main()
