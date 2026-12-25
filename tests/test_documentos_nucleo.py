# -*- coding: utf-8 -*-
"""Os documentos do núcleo dizem o que o código faz.

O BRIEFING traz, em cada uma das doze partes, as linhas-padrão num bloco ```text com marcadores <...>. Aqui, cada linha
que o motor escreve casa com uma linha-padrão da parte dela, e cada linha-padrão tem uma linha do motor que a usa. Os
outros testes conferem o modelo da admissão contra o gerador, os caminhos citados e o mapa do repositório.
Rodar: python3 -m unittest discover -s tests -p test_documentos_nucleo.py
"""
import contextlib
import copy
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "gerador"), str(RAIZ / "tests")]
import conferir  # noqa: E402
import conferir_real  # noqa: E402
import entrega  # noqa: E402
import evolucao_anterior  # noqa: E402
import ficha_cola  # noqa: E402
import gerar_admissao  # noqa: E402
import motor  # noqa: E402
from evolucao import lab_limpo  # noqa: E402
from test_skills import SKILLS, verificar_caminhos  # noqa: E402

BRIEFING = (RAIZ / "docs" / "BRIEFING.md").read_text(encoding="utf-8")
SECOES = ["Sinais", "As doze partes", "Limiares", "O que muda a cada plantão", "Admissão", "Leitura"]
PARTES = ("cabecalho", "abertura", "antecedentes", "dispositivos", "uso", "exames_complementares", "vitais",
          "laboratorio", "exame_fisico", "evolucao", "impressao", "conduta")
NUCLEO = ("CLAUDE.md", "README.md", "PROJECT_ANATOMY.md", "docs/BRIEFING.md", "docs/formato-entrega.md",
          "docs/PENDENTE.md", "docs/instrucoes-projeto.md")

N = r"\d+(?:\.\d{3})*(?:,\d+)?"
MARCADORES = {"N": r"\d+", "n": r"\d+", "dd/mm/aa": r"\d\d/\d\d/\d\d", "dd-mm-aa": r"\d\d-\d\d-\d\d", "dd/mm": r"\d\d/\d\d",
              "dd/mm hh:mm": r"\d\d/\d\d \d\d:\d\d", "hh": r"\d\d", "valor": rf"-?{N}", "máx": N, "mín": N,
              "série": rf"{N}(?: => {N})*", "exame": r"[^/|]+", "unidade": r"[^\W\d][\w/%]*",
              "janela": r"(?:24 h|\d\d - \d\d h)",
              'valores separados por " / "': rf"(?:< )?{N}(?: / (?:< )?{N})*"}
CONTAGEM = re.compile(rf" \[(?:<N>x <limite>|\d+x [<>] {N})\]")  # os números moram na tabela de limiares


def secao(texto, titulo, nivel="##"):
    """O texto entre um título e o próximo do mesmo nível ou de nível acima."""
    m = re.search(rf"^{nivel} {re.escape(titulo)}\n(.*?)(?=^#{{2,{len(nivel)}}} |\Z)", texto, re.M | re.S)
    return m.group(1) if m else ""


def linhas_padrao(texto):
    blocos = re.findall(r"^```text\n(.*?)^```", texto, re.M | re.S)
    return [linha for b in blocos for linha in b.splitlines() if linha.strip()]


def expressao(padrao):
    """"PAS: <máx> - <mín> mmHg" -> expressão. <A|B> sem espaço é escolha literal; marcador livre é qualquer texto.
    "Outros: <item> / ..." são um ou mais itens com o mesmo separador; a unidade fica só no item que a tem."""
    lista = re.fullmatch(r"([^:<]+: )(.+)( / | \+ )\.\.\.", padrao)
    if lista:
        rotulo, item, sep = lista.groups()
        item = expressao(item.removesuffix(" <unidade>")) + (
            f"(?: {MARCADORES['unidade']})?" if item.endswith(" <unidade>") else "")
        return f"{re.escape(rotulo)}{item}(?:{re.escape(sep)}{item})*"
    def marcador(m):
        nome = m.group(1)
        if "|" in nome and " " not in nome:
            return "(?:" + "|".join(map(re.escape, nome.split("|"))) + ")"
        return MARCADORES.get(nome, ".+")
    partes = re.split(r"(<[^<>\s][^<>]*>)", CONTAGEM.sub("", padrao))
    return "".join(re.sub(r"<(.+)>", marcador, p) if i % 2 else re.escape(p) for i, p in enumerate(partes))


def casa(padrao, linha, parte):
    """A linha segue o padrão. No laboratório, o item sem valor sai da linha e os outros mantêm a ordem."""
    if re.fullmatch(expressao(padrao), linha):
        return True
    if parte != "laboratorio" or " | " not in padrao:
        return False
    itens = iter(padrao.split(" | "))
    return all(any(re.fullmatch(expressao(p), x) for p in itens) for x in linha.split(" | "))


def leito_com_as_variacoes():
    """O leito do exemplo com as formas que ele não tem: retirado, troca, conector da abertura, prévios, alto fluxo, janelas diferentes,
    linha livre do balanço, só o peso e só a altura, vitais em 24 h com o balanço parcial, dois valores de Dx e gaso sem o
    tipo com os outros seis itens."""
    plantao = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
    leito = plantao["leitos"][0]
    leito.pop("altura_cm")
    leito["dispositivos"] = [
        {"nome": "IOT"}, {"nome": "CVC", "sitio": "VJID", "inicio": "28/12", "fim": "30/12/25"},
        {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "01/01/26"},
        {"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"},
        {"nome": "SNE", "inicio": "30/12/25", "troca": {"nome": "SNG", "data": "01/01/26"}},
        {"nome": "IOT", "inicio": "28/12", "fim": "30/12/25", "troca": {"nome": "TQT", "data": "30/12/25"}},
        "Outros - AVP em MSE (20G)"]
    leito["uso"] = {
        "dva": [], "sedacao": ["Midazolam", "Fentanil"], "npt": False, "tne": True,
        "antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"}, {"nome": "Vancomicina", "inicio": "31/12/25"}],
        "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"},
                                 {"nome": "Azitromicina", "inicio": "28/12/25", "fim": "28/12/25"}],
        "hemocomponentes": [{"item": "02CH", "data": "31/12/25"}, {"item": "01CH", "data": "01/01/26"}]}
    leito["exames_complementares"] = ["Exames Externos:", "- TC de tórax (28/12/25): derrame.", "=> Demais achados: x."]
    leito["sup_o2"] = "CNAF 50 L/min FiO2 40%"
    leito["dieta"] = "TNE SNE 40 ml/h (dieta polimérica)"
    leito["vitais"] = {"PAS": {"07": 100, "19": 80}, "SpO2": {"07": 95, "19": 90}}
    leito["ganhos"] = [{"nome": "dieta", "serie": {"07": 50, "14": 50}}]
    leito["perdas"] = [{"nome": "diurese SVD", "serie": {h: 10 for h in ("07", "09", "11", "13", "14")}}]
    leito["outros_balanco"] = ["PVC: 8 mmHg"]
    leito["infusoes_continuas"] = [{"droga": "Vasopressina", "ampolas": 1, "diluente_ml": 99}]
    leito["laboratorio"] = ["NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12 | P: 3,5", "Gaso (01/01 05:40): pH 7,31 / pCO2 34 / HCO3 17 / BE -8 / SatO2 94 / Lactato 3,1",
                            "Outros: PCR 100 => 80 / INR 1,2 / TTPA 30 => 45 s"]
    leito["impressao"] = ["Choque séptico: em melhora.", "=> Foco pulmonar"]
    leito["conduta"] = ["1. Renal: UR e CR amanhã.", "2. Profilaxias: TEV: Enoxaparina; LAMG: Pantoprazol; "
                        "cabeceira 30º."]
    sem_peso = copy.deepcopy(leito)
    sem_peso.pop("peso_kg")
    sem_peso.update(internacao="internação UTI devido quadro de", altura_cm=172, vitais={}, uso={**leito["uso"], "antibioticos": [], "sedacao": [],
                                    "hemocomponentes": [{"item": "02CH", "data": "31/12/25"}]},
                    laboratorio=["Outros: TTPA 30 => 45 s"],
                    infusoes_continuas=[{"droga": "Noradrenalina", "ampolas": 4, "diluente_ml": 234, "ml_h": [3, 2]}])
    dia_inteiro = copy.deepcopy(leito)  # vitais das 07 às 05 h, balanço até as 18 h
    dia_inteiro.pop("peso_kg")
    dia_inteiro["vitais"] = {"PAS": {f"{h % 24:02d}": 100 for h in range(7, 30, 2)}, "Dx": {"07": 130, "17": 150}}
    dia_inteiro["perdas"] = [{"nome": "diurese SVD", "serie": {f"{h:02d}": 10 for h in range(7, 19)}}]
    dia_inteiro["ganhos"] = [{"nome": "dieta", "serie": {"07": 50, "18": 50}}]
    return {"meta": plantao["meta"], "leitos": [leito, sem_peso, dia_inteiro]}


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
                    self.assertTrue(any(casa(p, linha, parte) for p in padroes),
                                    f"o motor escreve \"{linha}\" e nenhuma linha-padrão da parte casa")
                for p in padroes:
                    self.assertTrue(any(re.fullmatch(expressao(p), linha) for linha in linhas),
                                    f"linha-padrão que o motor não escreve no exemplo nem nas variações: \"{p}\"")

    def test_linha_da_evolucao_anterior_em_outra_forma(self):
        """O que o leitor e o motor fazem com a linha da anterior, e a regra escrita uma vez no BRIEFING."""
        def blocos(*linhas, **muda):
            lidos, _ = evolucao_anterior.ler(["99 - PACIENTE FICTÍCIO DE EXEMPLO", "EVOLUÇÃO DIURNA UTI 2 01/01/26", "",
                                              *linhas])
            leito = evolucao_anterior.para_o_contrato(lidos["99"])
            leito["uso"].update(muda.pop("uso", {}))
            leito.update(muda)
            return motor.fixos.antecedentes(leito) + motor.fixos.dispositivos(leito) + motor.fixos.uso(leito, "02/01/2026")
        for linhas in (("ALERGIAS: Nega.",), ("Peso aprox.: 70kg.",),
                       ("Uso:", "Drogas Vasoativas: Não || Sedação: Não"),
                       ("Uso:", "Antibióticos: Ceftriaxona (28/12/25 a 30/12/25) // Tazocin (30/12/25 a 31/12/25)"),
                       ("Dispositivos:", "SVD - Não (28/12/25-30/12/25)"), ("Dispositivos:", "SVD - Não (28/12/25 a ?)"),
                       ("Dispositivos:", "IOT - Não (28/12 a 30/12/25) => nova IOT (30/12 a 31/12/25)")):
            with self.subTest(linhas[-1]):
                self.assertEqual(blocos(*linhas), [linhas[-1]])
        self.assertEqual(blocos("ALERGIAS: Nega.", alergia="Dipirona"), ["Alergias: Dipirona"])
        self.assertEqual(blocos("Uso:", "Drogas Vasoativas: Não || Sedação: Não", uso={"dva": ["Noradrenalina"]}),
                         ["Drogas Vasoativas: Noradrenalina", "Sedação: Não."])
        self.assertEqual(blocos("Uso:", "Antibióticos: Sim - Tazocin (30/12/25 - Atual)"),
                         ["Antibióticos: Sim - Tazocin (D3, I: 30/12/25 - Atual)"])
        # onde a regra acaba: o que sai da linha do peso, a lista embaixo do rótulo e a linha do Uso que o leitor não lê
        for linhas, sai in ((("Peso estimado: 70 kg (balança).",), ["Peso: 70 kg"]),
                            (("Peso aprox.: 70kg | IMC 24",), ["Peso: 70 kg"]),
                            (("Peso aprox.: 70kg | Peso predito: 66 kg",), ["Peso: 70 kg"]),
                            (("ALERGIAS:", "Dipirona", "AAS"), ["Alergias: Dipirona; AAS"])):
            with self.subTest(linhas[0]):
                self.assertEqual(blocos(*linhas), sai)
        for linha in ("Antibióticos: Ceftriaxona (28/12/25 a 30/12/25)",
                      "Antibióticos: Ceftriaxona (28/12/25 a 30/12/25) // Tazocin (30/12/25 - Atual)"):
            with self.subTest(linha):
                self.assertEqual(blocos("Uso:", linha), [])
                lidos, avisos = evolucao_anterior.ler(["99 - PACIENTE FICTÍCIO DE EXEMPLO",
                                                       "EVOLUÇÃO DIURNA UTI 2 01/01/26", "", "Uso:", linha])
                self.assertEqual(lidos["99"]["uso_nao_lido"], [linha])
                self.assertTrue(any("passar para `uso` na mão" in a and linha in a for a in avisos))

        texto = " ".join(BRIEFING.split())
        partes = secao(BRIEFING, "As doze partes")
        self.assertEqual(texto.count("sai como na anterior enquanto o valor for o mesmo"), 1)
        abertura = " ".join(partes.split("### 1.")[0].split())
        for regra in ("são a forma do paciente novo e a de quando o valor muda: linha de peso, de alergias ou do Uso em outra "
                      "forma, que o leitor lê inteira numa linha só, sai como na anterior",
                      "Fonte entre parênteses, IMC e peso predito saem da linha do peso, que vai para a linha-padrão.",
                      "Linha do Uso que o leitor não lê vira aviso, e se passa para `uso` na mão."):
            with self.subTest(regra):
                self.assertIn(regra, abertura)
        for antiga in ("sai sempre com este rótulo", "Um item por linha, só nome e datas"):
            self.assertNotIn(antiga, texto)
        for titulo, regra in (
                ("4. Dispositivos", "com o período; fim desconhecido, `?`. Período com hífen e troca por dispositivo que "
                                    "também já saiu ficam como na evolução anterior."),
                ("5. Uso", "a linha do antibiótico em uso sai sempre na forma acima, com o D do dia."),
                ("5. Uso", "Só cursos encerrados: `Antibióticos: Não.` e, embaixo, os Prévios.")):
            with self.subTest(regra):
                self.assertIn(regra, " ".join(secao(partes, titulo, "###").split()))

    def test_peso_e_altura_tem_linha_padrao_propria(self):
        """Na parte 3, "<rótulo dos antecedentes>: <texto>" casa com qualquer linha: só vale o do rótulo."""
        padroes = linhas_padrao(secao(secao(BRIEFING, "As doze partes"),
                                      "3. História, antecedentes, peso, medicações e alergias", "###"))
        medidas = [x for x in linhas_do_motor()["antecedentes"] if x.startswith(("Peso: ", "Altura: "))]
        self.assertEqual(medidas, ["Peso: 70 kg | Altura: 172 cm", "Peso: 70 kg", "Altura: 172 cm"])
        for linha in medidas:
            with self.subTest(linha):
                rotulo = linha.split(" ")[0]
                self.assertTrue(any(casa(p, linha, "antecedentes") for p in padroes if p.startswith(rotulo)))

    def test_vitais_com_as_janelas_e_o_numero_de_valores_que_a_folha_traz(self):
        """As linhas do leito com o dia inteiro nos vitais: o título com `24 h` de um lado só e o Dx de dois valores."""
        padroes = linhas_padrao(secao(secao(BRIEFING, "As doze partes"), "7. Sinais vitais e balanço", "###"))
        do_motor = linhas_do_motor()["vitais"]
        for linha in ("Sinais vitais 24 h + balanço 07 - 19 h:", "Dx: 150 / 130 mg/dl"):
            with self.subTest(linha):
                self.assertIn(linha, do_motor)
                self.assertTrue(any(casa(p, linha, "vitais") for p in padroes))

    def test_casos_da_admissao_e_texto_da_conduta(self):
        """Regras que só o BRIEFING guarda: as skills apontam para cá."""
        partes = secao(BRIEFING, "As doze partes")
        casos = [("Admissão", secao(BRIEFING, "Admissão"), regra) for regra in (
            r"Reinternação", r"Vindo de outra UTI", r"Pós-operatório imediato", r"anticoagulante e antiagregante\s+primeiro",
            r"começa pela conduta que ele ditou", r"os cinco dispositivos de base e os cinco itens do\s+Uso vão sempre",
            r"D do antibiótico[^\n]*\n?[^\n]*sai do\s+motor")]
        casos += [("Leitura", secao(BRIEFING, "Leitura"), r"sigla e\s+nome saem"),
                  ("Sinais", secao(BRIEFING, "Sinais"), r"todos os acentos"),
                  ("Plano", secao(partes, "12. Plano", "###"), r"\"conforme\s+protocolo\""),
                  ("Plano", secao(partes, "12. Plano", "###"), r"mecanismo de ação")]
        for onde, texto, regra in casos:
            with self.subTest(onde=onde, regra=regra):
                self.assertRegex(texto, regra)
        self.assertNotIn("não passa pelo motor", BRIEFING)

    def test_modelo_da_admissao_na_ordem_que_o_gerador_le(self):
        def rotulos(linhas):
            return [m.group(0) if m else x.strip() for x in linhas
                    if (m := gerar_admissao.EM_LINHA.match(x)) or x.strip() in gerar_admissao.SECOES]
        modelo = linhas_padrao(secao(BRIEFING, "Admissão"))
        nota = (RAIZ / "tests" / "fixtures" / "admissao-ficticia.txt").read_text(encoding="utf-8").splitlines()
        self.assertTrue(modelo, "falta o modelo da admissão")
        self.assertEqual([re.sub(r"\(.*?\)", "()", x) for x in rotulos(modelo)],
                         [re.sub(r"\(.*?\)", "()", x) for x in rotulos(nota)])
        titulo = "ADMISSÃO UTI 2 - 31/12/25 NOTURNO"
        for linha, padrao in zip((nota[0], titulo), modelo):
            self.assertRegex(linha, rf"^{expressao(padrao)}$")
        with tempfile.TemporaryDirectory() as tmp:  # o gerador e o leitor aceitam o título do modelo
            arquivo = Path(tmp) / "nota.txt"
            arquivo.write_text("\n".join([nota[0], titulo, *nota[2:]]), encoding="utf-8")
            self.assertEqual(gerar_admissao.nome_do_cabecalho(arquivo), "31-12-25-uti2-admissao-leito98.docx")
            leitos, _ = evolucao_anterior.ler(evolucao_anterior.linhas_do_arquivo(arquivo))
        (lido,) = leitos.values() if isinstance(leitos, dict) else leitos
        self.assertEqual((lido["documento"], lido["data"]), ("admissão", "31/12/25"))

    def test_antibiotico_da_admissao_na_forma_da_parte_5(self):
        def do_uso(texto):
            return [x for x in linhas_padrao(texto) if x.startswith("Antibióticos: ") and "Sim" in x]
        (modelo,) = do_uso(secao(BRIEFING, "Admissão"))
        forma = "Sim - <antibiótico> (D<n>, I: <dd/mm/aa> - Atual)"
        self.assertIn(forma, " ".join(do_uso(secao(BRIEFING, "As doze partes"))))
        self.assertIn(forma, modelo)

    def test_admissao_sem_interrogacao_e_com_o_d_escrito_na_nota(self):
        """O gerador da admissão acusa "?" e passa o D como está na nota; o BRIEFING diz as duas coisas."""
        nota = (RAIZ / "tests" / "fixtures" / "admissao-ficticia.txt").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp, mock.patch("shutil.which", return_value=None):
            entrada, word = Path(tmp) / "nota.txt", Path(tmp) / "nota.docx"
            entrada.write_text(nota.replace("FC: 112 bpm", "FC: ? bpm").replace("(D1, I:", "(D7, I:"), encoding="utf-8")
            gerar_admissao.gerar(entrada, word)
            erros, _ = gerar_admissao.conferir_admissao(word)
            texto = "\n".join(p.text for p in gerar_admissao.Document(str(word)).paragraphs)
        self.assertTrue(any("FC: ? bpm" in e for e in erros), erros)
        self.assertIn("(D7, I: 31/12/25 - Atual)", texto)
        for titulo, regra in (("Admissão", r"sem `\?`: a linha ou o valor ilegível fica de\s+fora"),
                              ("Admissão", r"D do antibiótico vai escrito na nota \(início = D0\)"),
                              ("Leitura", r"vira `\?`\*\*, no lugar do valor; na nota de admissão, fica de\s+fora"),
                              ("Leitura", r"Na nota de admissão, o D\s+vai escrito")):
            with self.subTest(regra):
                self.assertRegex(secao(BRIEFING, titulo), regra)

    def test_regras_dele_da_gasometria_e_do_plano(self):
        partes = secao(BRIEFING, "As doze partes")
        for titulo, regra in (("8. Laboratório", r"sem comparação com o\s+sérico"),
                              ("8. Laboratório", r"pH e os leucócitos da urina"),
                              ("12. Plano", r"Mantenho cuidados intensivos")):
            with self.subTest(regra):
                self.assertRegex(secao(partes, titulo, "###"), regra)

    def test_zero_a_direita_por_linha(self):
        """Corta em cada exame das linhas-padrão; Gaso e Outros saem como no laudo."""
        regra = " ".join(re.search(r"^- Zero à direita: (.*?)(?=^- )", BRIEFING, re.M | re.S).group(1).split())
        corta, resto = regra.split(". Gaso e Outros", 1)
        for sigla in ("HB", "HT", "PLAQ", "LEUCO", "UR", "CR", "NA", "K", "MG", "CAI", "P"):
            uma_casa = lab_limpo(f"{sigla}: 1,00") == f"{sigla}: 1,0"
            with self.subTest(sigla):
                self.assertNotEqual(lab_limpo(f"{sigla}: 1,00"), f"{sigla}: 1,00")
                self.assertIn("eletrólitos" if sigla in ("NA", "CAI", "P") else sigla, re.findall(r"\w+", corta))
                self.assertEqual(sigla in re.findall(r"\w+", corta.split("; ")[1]), uma_casa)
        for linha in ("Gaso arterial (01/01 05:40): pH 7,310", "Outros: INR 1,10"):
            self.assertEqual(lab_limpo(linha), linha)
        self.assertRegex(resto, r"^ saem como no laudo \(pH 7,310\)")

    def test_admissao_o_que_o_gerador_acusa_e_a_meta_do_plano(self):
        texto = " ".join(secao(BRIEFING, "Admissão").split())
        self.assertIn("O gerador acusa erro na nota com `?` e com nota de leitura (ilegível, rasurado, não registrado).",
                      texto)
        self.assertIn("Meta numérica: só a da fonte ou a que ele ditou.", texto)
        self.assertNotIn("usual do problema", texto)


class FichaCola(unittest.TestCase):
    """As regras da ficha-cola moram no docs/formato-entrega.md."""
    FORMATO = (RAIZ / "docs" / "formato-entrega.md").read_text(encoding="utf-8")

    def coluna(self, titulo):
        return " ".join(secao(self.FORMATO, titulo, "###").split())

    def test_perdas_da_grade(self):
        perdas = ("diurese SVD", "diurese espontânea", "evacuação", "fezes", "resíduo gástrico", "débito SNG",
                  "UF (CVVHDF)", "dreno")
        r = motor.compute_leito({"leito": "1", "perdas": [{"nome": p, "ml": 10} for p in perdas]}, {})
        _, grade = ficha_cola.celulas_da_grade(r)
        self.assertEqual(dict(grade), {"Diurese": "20 ml", "Evacuação": "20", "Resíduo": "10 ml", "SNG": "10 ml",
                                       "UF": "10 ml", "Dreno": "10 ml", "BH": "-80 ml"})
        texto = self.coluna("Coluna 1: CONTROLES")
        self.assertIn("Cada perda sai com o nome inteiro", texto)
        curtas = re.search(r"as formas curtas são (.*?)\. - ", texto).group(1)
        pares = re.findall(r"`(\w+)` \(((?:[^()]|\([^()]*\))+)\)", curtas)
        self.assertEqual({(curta, nome.lower()) for curta, nome in pares},
                         {(curta, nome.lower()) for nome, curta in ficha_cola.ROTULO_CURTO.items()})
        self.assertIn("As de diurese vão somadas em Diurese; as fecais (evacuação, fezes), em Evac.", texto)

    def test_bomba_fora_da_tabela_depois_das_do_motor(self):
        linhas = ficha_cola.infusoes_da_ficha({"infusoes": [{"grupo": "DVA", "ficha": "do motor"}]},
                                              {"infusoes": [["DVA", ["à mão"]]]})
        self.assertEqual(linhas, [["DVA", ["do motor", "à mão"]]])
        self.assertIn("Droga fora da tabela do motor, escrita à mão no mesmo rótulo, fica depois das do motor.",
                      self.coluna("Coluna 2: PRESCRIÇÃO"))

    def test_pendencias_de_3_a_7(self):
        self.assertIn("PENDÊNCIAS com □: de 3 a 7, uma linha cada", self.coluna("Coluna 3"))

    def test_seta_e_nota_de_leitura_so_na_evolucao(self):
        doc = gerar_admissao.Document()
        doc.styles["Normal"].font.name = conferir.E.FONTE
        doc.add_paragraph("ilegível ↑")
        with tempfile.TemporaryDirectory() as tmp:
            word = Path(tmp) / "x.docx"
            doc.save(word)
            erros = {evo: len(conferir.conferir_docx(word, {conferir.E.CORPO}, evolucao=evo)[0]) for evo in (True, False)}
        self.assertEqual(erros, {True: 2, False: 0})
        self.assertRegex(secao(self.FORMATO, "Conferência"),
                         r"travessão entre números; na evolução, também sem\s+seta ↑ ↓ e sem nota de leitura")


class DocumentosDoNucleo(unittest.TestCase):
    def test_caminhos_citados_existem(self):
        base = RAIZ / "skills" / "plantao" / "SKILL.md"  # o verificador das skills resolve a partir da raiz também
        for doc in NUCLEO:
            with self.subTest(doc):
                texto = (RAIZ / doc).read_text(encoding="utf-8")
                faltas = [f.replace(str(base), doc) for f in verificar_caminhos(texto, base, RAIZ)]
                self.assertEqual(faltas, [])

    def test_codigos_de_saida_iguais_aos_da_entrega(self):
        texto = (RAIZ / "docs" / "formato-entrega.md").read_text(encoding="utf-8")
        tabela = {int(c): d for c, d in re.findall(r"^\| (\d) \| (.+) \|$", texto, re.M)}
        exemplo = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
        sem_ficha = copy.deepcopy(exemplo)
        sem_ficha["leitos"][0].pop("ficha")
        with tempfile.TemporaryDirectory() as tmp, mock.patch("shutil.which", return_value=None):
            casos = (("`ficha`", entrega.entregar_plantao(sem_ficha, tmp)),
                     ("LibreOffice", entrega.entregar_plantao(exemplo, tmp)),
                     ("--sem-ajuste", entrega.entregar_plantao(exemplo, tmp, ajuste=False)))
        self.assertEqual([r.codigo for _, r in casos], [2, 2, 4])
        for termo, rodada in casos:
            with self.subTest(termo):
                self.assertIn(termo, tabela[rodada.codigo])

    def test_conferencia_com_as_evolucoes_reais(self):
        """O comando está no CLAUDE.md, e os códigos de saída do formato-entrega são os do conferir_real.py."""
        comando = "python3 gerador/conferir_real.py <pasta do plantão>"
        self.assertIn(comando, " ".join((RAIZ / "CLAUDE.md").read_text(encoding="utf-8").split()))
        texto = secao((RAIZ / "docs" / "formato-entrega.md").read_text(encoding="utf-8"), "Conferência com as evoluções reais")
        self.assertIn(comando, " ".join(texto.split()))
        codigos = dict(re.findall(r"^- `(\d)`: (.+?)(?=^- |^$)", texto, re.M | re.S))
        self.assertEqual(sorted(codigos), ["0", "1"])
        golden = (RAIZ / "tests" / "golden" / "evolucao-exemplo.txt").read_text(encoding="utf-8").replace(
            "/26", "/27").replace("/25", "/26")  # a forma é cobrada do dia 20/12/2026 em diante
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            vazia = conferir_real.main([tmp])
            (Path(tmp) / "evolucoes.txt").write_text(golden, encoding="utf-8")
            certa = conferir_real.main([tmp])
            sem_data = golden.replace("UTI 2 01/01/27", "UTI 2").replace("Vasoativas: Nora", "Vasoativas: 2 Nora")
            (Path(tmp) / "evolucoes.txt").write_text(sem_data, encoding="utf-8")
            cobrada = conferir_real.main([tmp])
            (Path(tmp) / "evolucoes.txt").rename(Path(tmp) / "19-12-26-evolucoes.txt")
            antiga = conferir_real.main([tmp])
        self.assertEqual((vazia, certa, cobrada, antiga), (1, 0, 1, 0))
        self.assertIn("Sem data no título, vale a do começo do nome (`dd-mm-aa`) do arquivo ou da pasta; sem nenhuma, o "
                      "documento é cobrado como novo.", " ".join(texto.split()))
        self.assertIn("nada para conferir", " ".join(codigos["1"].split()))
        self.assertIn(f"{conferir_real.FORMATO_DESDE:%d/%m/%Y}", texto)

    def test_anatomia_cita_cada_pasta_e_cada_arquivo_do_gerador(self):
        texto = (RAIZ / "PROJECT_ANATOMY.md").read_text(encoding="utf-8")
        itens = [p.relative_to(RAIZ).as_posix() for pasta in ("gerador", "gerador/motor", "gerador/contrato", "docs",
                                                              "n8n/exames", "sync")
                 for p in sorted((RAIZ / pasta).iterdir()) if p.is_file() and p.suffix != ".pyc"]
        faltam = [i for i in itens + [f"skills/{s}/" for s in SKILLS] if f"`{i}`" not in texto]
        self.assertEqual(faltam, [], "acrescente ao mapa")

    def test_decisoes_de_dezembro_registradas(self):
        texto = (RAIZ / "docs" / "DECISOES.md").read_text(encoding="utf-8")
        for data in ("13/12/2026", "15/12/2026", "20/12/2026", "24/12/2026", "25/12/2026"):
            with self.subTest(data):
                self.assertRegex(texto, rf"(?m)^\| {data} \| \S")

    def test_decisoes_da_rodada_2_na_tabela(self):
        """Ordens dele de 25/12/2026, uma linha para cada uma."""
        decisoes = (RAIZ / "docs" / "DECISOES.md").read_text(encoding="utf-8")
        linhas = re.findall(r"^\| 25/12/2026 \| (.+) \|$", decisoes, re.M)
        for trechos in (("extração", "`extracao" + "-web/`", "sai do repositório"),
                        ("Teste só com dado real", "estrutura", "skills/ler-folha-de-controle/references/amostras/",
                         "`PLANTAO_REAL`"),
                        ("cartão do estágio", "`## Entrada e saída`")):
            with self.subTest(trechos[0]):
                self.assertEqual(len([x for x in linhas if all(t in x for t in trechos)]), 1)

    def test_dado_de_teste_do_plano_da_rodada_1_aponta_a_rodada_2(self):
        plano = (RAIZ / "docs" / "superpowers" / "plans" / "2026-12-25-skills-clinicas.md").read_text(encoding="utf-8")
        (item,) = [i for i in secao(plano, "Restrições globais").split("\n- ") if i.startswith("Dado de teste")]
        self.assertIn("`docs/superpowers/plans/2026-12-25-skills-clinicas-rodada-2.md`", item)

    def test_forma_da_evolucao_anterior_fechada_na_decisao_e_no_plano(self):
        """Peso, alergias e Uso em outra forma: decidido pela evolução real de 20/12/2026."""
        plano = (RAIZ / "docs" / "superpowers" / "plans" / "2026-12-25-skills-clinicas.md").read_text(encoding="utf-8")
        decisoes = (RAIZ / "docs" / "DECISOES.md").read_text(encoding="utf-8")
        abertos = secao(decisoes, "Em aberto (esperam a palavra dele)", "###")
        self.assertTrue(abertos)
        for fechado in ("Fechado", "Alergias:", "itens do Uso"):
            self.assertNotIn(fechado, abertos)
        forma = secao(plano, "3. Texto de referência")
        for antiga in ("sempre com este rótulo", "Itens do Uso: um por linha"):
            self.assertNotIn(antiga, forma)
        ponto = re.search(r"^4\. .*?(?=^5\. )", secao(plano, "6. Pontos em aberto (vão para a descrição do pedido)"),
                          re.M | re.S).group()
        self.assertIn("Fechado", ponto)
        linha = "\n".join(re.findall(r"^\| 25/12/2026 \| (.*enquanto o valor for o mesmo.*) \|$", decisoes, re.M))
        for onde, texto in (("DECISOES", linha), ("plano, seção 3", forma), ("plano, ponto 4", ponto)):
            with self.subTest(onde):
                texto = " ".join(texto.split())
                self.assertIn("que o leitor lê inteira numa linha só, sai como na anterior enquanto o valor for o mesmo", texto)
                self.assertIn("evolução real de 20/12", texto)

    def test_auditoria_do_sasi_aponta_o_limiar_do_script(self):
        """Plaquetas sem unidade: o limiar mora em gerador/motor/conversoes.py. A FiO2 o script só confere na conta do P/F:
        a linha diz a faixa para o resto, e é a do script."""
        from conversoes import converter
        self.assertTrue(converter({"plaq": 5000})["plaq_unit_ambiguous"])
        texto = (RAIZ / "skills" / "gravar-no-banco-sasi" / "references" / "auditoria-dos-valores-extraidos.md").read_text(
            encoding="utf-8")
        plaquetas, fio2 = (re.findall(rf"^\| {rotulo} \|.*$", texto, re.M) for rotulo in ("Plaquetas sem unidade", "FiO2"))
        self.assertEqual((len(plaquetas), len(fio2)), (1, 1))
        self.assertRegex(plaquetas[0], r"`gerador/motor/conversoes\.py`.*`plaq_unit_ambiguous`")
        self.assertNotRegex(plaquetas[0], r"\d")

        self.assertRegex(fio2[0], r"com ou sem gasometria.*`gerador/motor/conversoes\.py` só a confere na conta do P/F.*"
                                  r"`physiological_error`")
        minimo, maximo = map(int, re.search(r"fora de (\d+) a (\d+)%", fio2[0]).groups())
        fracoes = re.search(r"\((\d,\d+) a (\d) em fração\)", fio2[0]).groups()
        self.assertEqual([float(f.replace(",", ".")) for f in fracoes], [minimo / 100, maximo / 100])
        for valor, marca in ((minimo, False), (maximo, False), (*fracoes[:1], False), (minimo - 1, True), (maximo + 1, True)):
            with self.subTest(valor):
                saida = converter({"po2": 80, "fio2": valor, "gaso": "arterial"})
                self.assertEqual("fio2" in saida.get("requires_review", []), marca)

    def test_plano_do_n8n_testa_com_o_dado_real(self):
        texto = " ".join((RAIZ / "docs" / "PLANO-N8N.md").read_text(encoding="utf-8").split())
        self.assertIn("**Pronto quando** um plantão real dele, lido da pasta do plantão, sai de ponta a ponta", texto)

    def test_amostras_reais_como_fato_em_uma_linha(self):
        texto = (RAIZ / "docs" / "PENDENTE.md").read_text(encoding="utf-8")
        (linha,) = [x for x in texto.splitlines() if "references/amostras/" in x]
        self.assertRegex(linha, r"^- `skills/ler-folha-de-controle/references/amostras/` .*\breais\b.*\.$")

    def test_readme_diz_de_onde_os_testes_leem(self):
        texto = " ".join((RAIZ / "README.md").read_text(encoding="utf-8").split())
        self.assertIn("Os testes leem os plantões reais da pasta do plantão, pela variável `PLANTAO_REAL`.", texto)

    def test_rota_de_controles_labs_e_prescricao(self):
        """Cada parte do pedido tem a sua skill; a ler-folha-de-controle só lê a folha."""
        texto = (RAIZ / "docs" / "instrucoes-projeto.md").read_text(encoding="utf-8")
        rota = re.search(r"^3\. (.*?)(?=^4\. )", texto, re.M | re.S).group(1)
        for skill in ("ler-folha-de-controle", "ler-exames-pelo-chrome", "ler-exames-pelo-n8n", "plantao"):
            with self.subTest(skill):
                self.assertIn(f"skills/{skill}/SKILL.md", rota)


class ForaDosDocumentos(unittest.TestCase):
    """Ordens dele de 25/12/2026: documento, skill, esquema e código citam só o que está no repositório e em uso. Os
    planos são registro."""
    PLANOS = "docs/superpowers/plans/"
    PLANO_RODADA_2 = PLANOS + "2026-12-25-skills-clinicas-rodada-2.md"

    def achados(self, padrao, fora):
        try:
            arquivos = subprocess.run(["git", "-C", str(RAIZ), "ls-files", "-z"], capture_output=True, text=True,
                                      check=True).stdout.split("\0")
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("sem git")
        achados = []
        for nome in filter(None, arquivos):
            if nome.startswith(fora) or not (RAIZ / nome).is_file():
                continue
            texto = (RAIZ / nome).read_text(encoding="utf-8", errors="replace")
            achados += [(nome, texto.count("\n", 0, m.start()) + 1) for m in re.finditer(padrao, texto, re.I)]
        return achados

    def test_pagina_de_extracao_so_na_decisao(self):
        for caminho in ("extracao" + "-web", "tests/pagina", "tests/test_pagina.py"):
            with self.subTest(caminho):
                self.assertFalse((RAIZ / caminho).exists())
        achados = self.achados(r"extracao[-]web|p[aá]gina\s+de\s+extra|test_pagina\.|playwrigh[t]|chromiu[m]",
                               (self.PLANOS, "tests/test_documentos_nucleo.py"))
        self.assertEqual({nome for nome, _ in achados}, {"docs/DECISOES.md"}, achados)
        self.assertEqual(len({linha for _, linha in achados}), 1, achados)

    def test_plantao_de_exemplo_sem_citacao(self):
        achados = self.achados(r"gerador/exemplo|plantao-exempl[o]|tests/fixture[s]|tests/golde[n]|fict[ií]ci",
                               (self.PLANOS, "tests/", "gerador/exemplo/", ".gitignore"))
        self.assertEqual(achados, [])

    def test_plantao_de_exemplo_sem_citacao_em_prosa(self):
        """O documento também não cita o exemplo sem o caminho: "a ficha do exemplo", "--demo" do motor."""
        achados = self.achados(
            r"\b(?:d[oe]|no|BRIEFING e|skill,)\s+exemplo\b|exemplo\s+do\s+motor|evolucao\.py\s+--dem[o]",
            (self.PLANOS, "tests/", "skills/", "gerador/"))
        self.assertEqual(achados, [])

    def test_tipo_do_repositorio_sem_citacao(self):
        """O plano da rodada 2 cita a ordem com as palavras dela; o da rodada 1 é cobrado como os documentos."""
        achados = self.achados(r"reposit[óo]rio[^.|]{0,60}\bp[úu]blico|\b(?:para|do) o? ?CI\b(?=[.;,])",
                               (self.PLANO_RODADA_2, "tests/"))
        self.assertEqual(achados, [])


if __name__ == "__main__":
    unittest.main()
