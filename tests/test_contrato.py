# -*- coding: utf-8 -*-
"""Contrato do JSON do plantão, versão 2: o esquema, o validador de estrutura e a tabela do guia.
Rodar: python3 -m unittest discover -s tests"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import contrato as C  # noqa: E402
import evolucao_anterior as EA  # noqa: E402
import motor  # noqa: E402
import validar as V  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
GUIA = RAIZ / "gerador" / "schema-plantao.md"
GOLDEN = RAIZ / "tests" / "golden" / "evolucao-exemplo.txt"
ANTERIOR = RAIZ / "tests" / "fixtures" / "evolucao-anterior-ficticia.txt"

# todas as formas da seção "Contrato" do plano: cada campo novo, com as variações
BLOCOS = {
    "internacao": "re-internação em UTI",
    "problemas": ["Choque séptico de foco pulmonar", "=> Pneumonia comunitária grave", "LRA KDIGO I", "HAS"],
    "historia": [], "antecedentes": ["AP: HAS."], "muc": [],
    "dispositivos": [
        {"nome": "IOT"}, {"nome": "CVC", "sitio": "VJID", "inicio": "01/01/26"},
        {"nome": "Cateter arterial", "sitio": "radial E", "inicio": "?"},
        {"nome": "SVD", "inicio": "28/12", "fim": "30/12/25"},
        {"nome": "SNE", "inicio": "30/12/25", "troca": {"nome": "SNG", "data": "01/01/26"}},
        "Outros - AVP em MSE (20G)"],
    "uso": {"dva": ["Noradrenalina"], "sedacao": [], "antibioticos": [{"nome": "Tazocin", "inicio": "30/12/25"}],
            "antibioticos_previos": [{"nome": "Ceftriaxona", "inicio": "28/12/25", "fim": "30/12/25"}],
            "npt": False, "tne": True, "hemocomponentes": [{"item": "02CH", "data": "31/12/25"}]},
    "exames_complementares": ["Exames Externos:", "- RX de tórax (30/12/25): consolidação.", "=> Demais achados: não."],
    "fontes": {"blocos_fixos": {"documento": "admissão", "data": "31/12/25"},
               "vitais": {"documento": "folha de controle", "data": "01/01/26", "hora": "06:10"},
               "laboratorio": {"documento": "Banco de Resultados", "data": "01/01/26", "hora": "?"},
               "prescricao": {"documento": "prescrição", "data": "01/01/26"}},
}


def com(mudar):
    dados = copy.deepcopy(EXEMPLO)
    mudar(dados["leitos"][0], dados)
    return dados


def poe(*caminho, valor):
    """Função que grava `valor` no caminho do leito: poe("uso", "npt", valor="não")."""
    def mudar(leito, _):
        alvo = leito
        for passo in caminho[:-1]:
            alvo = alvo[passo]
        alvo[caminho[-1]] = valor
    return mudar


# 12 formas de errar: (o que muda no exemplo, o que a mensagem diz)
ERRADOS = {
    "texto onde é lista": (poe("problemas", valor="Choque"), "L99: `problemas` tem de ser lista de textos (veio \"Choque\")"),
    "número onde é texto": (poe("leito", valor=99), "`leito` tem de ser texto"),
    "texto onde é sim ou não": (poe("uso", "npt", valor="não"), "L99: `uso.npt` tem de ser true ou false (veio \"não\")"),
    "sim ou não onde é número": (poe("vitais", "FC", "07", valor=True), "L99: `vitais.FC.07` tem de ser número ou texto"),
    "campo do leito faltando": (lambda l, d: l.pop("uso"), "L99: falta `uso`"),
    "campo de item faltando": (lambda l, d: l["uso"]["antibioticos"][1].pop("inicio"),
                               "L99: falta `uso.antibioticos[1].inicio`"),
    "chave desconhecida no leito": (poe("dispositivo", valor=[]), "L99: `dispositivo` está fora do contrato"),
    "chave desconhecida em dispositivos": (poe("dispositivos", 1, "local", valor="VJID"),
                                           "L99: `dispositivos[1].local` está fora do contrato"),
    "chave desconhecida em meta": (lambda l, d: d["meta"].update(plantonista="?"),
                                   "meta: `plantonista` está fora do contrato"),
    "valor fora da lista": (poe("fontes", "blocos_fixos", "documento", valor="prontuário"),
                            "L99: `fontes.blocos_fixos.documento` tem de ser \"evolução\" ou \"admissão\""),
    "data fora da forma": (poe("dispositivos", 1, "inicio", valor="1 de janeiro"),
                           "L99: `dispositivos[1].inicio` tem de ser dd/mm/aa"),
    "lista vazia": (poe("problemas", valor=[]), "L99: `problemas` precisa de 1 item ou mais"),
}


class Estrutura(unittest.TestCase):
    def test_exemplo_cru_e_preparado_passam(self):
        self.assertEqual(C.validar_estrutura(EXEMPLO), [])
        self.assertEqual(C.validar_estrutura(motor.preparar(EXEMPLO)[0]), [])

    def test_todas_as_formas_do_contrato_passam(self):
        self.assertEqual(C.validar_estrutura(com(lambda l, d: l.update(copy.deepcopy(BLOCOS)))), [])

    def test_cada_erro_diz_o_campo_e_o_que_ele_tem_de_ser(self):
        for caso, (mudar, trecho) in ERRADOS.items():
            with self.subTest(caso):
                erros = C.validar_estrutura(com(mudar))
                self.assertEqual(len(erros), 1, erros)
                self.assertIn(trecho, erros[0])

    def test_sinal_vital_com_outro_nome_e_erro(self):  # o motor só escreve os oito: "Temp" sumia da evolução, sem aviso
        for nome in ("Temp", "SatO2", "SPO2", "PVC"):
            with self.subTest(nome):
                [erro] = C.validar_estrutura(com(poe("vitais", nome, valor={"07": 39})))
                self.assertIn(f"L99: `vitais.{nome}` está fora do contrato: os sinais são PAS, PAD, PAM, FC, FR, SpO2, TAX "
                              "e Dx; outra medida da folha vai em `outros_balanco`", erro)
        self.assertEqual(list(C.carregar()["$defs"]["leito"]["properties"]["vitais"]["properties"]), motor.ORDEM_VITAIS)

    def test_ordem_dos_antecedentes(self):
        self.assertEqual(C.validar_estrutura(com(poe("ordem_antecedentes", valor=["alergia", "antecedentes"]))), [])
        [erro] = C.validar_estrutura(com(poe("ordem_antecedentes", valor=["AP"])))
        self.assertIn("L99: `ordem_antecedentes[0]` tem de ser \"historia\" ou ", erro)

    def test_linhas_da_fonte(self):
        certa = [{"linha": "ALERGIAS: Nega.", "campos": {"alergia": "Nega."}}]
        self.assertEqual(C.validar_estrutura(com(poe("linhas_da_fonte", valor=certa))), [])
        [erro] = C.validar_estrutura(com(poe("linhas_da_fonte", valor=[{"linha": "ALERGIAS: Nega."}])))
        self.assertIn("L99: falta `linhas_da_fonte[0].campos`", erro)

    def test_problema_vazio_ou_subitem_sem_problema_e_erro(self):
        for problemas, item, forma in (([""], 0, "texto preenchido"), (["HAS", " "], 1, "texto preenchido"),
                                       (["=> só subitem"], 0, "sem \"=>\""), (["  => foco", "HAS"], 0, "sem \"=>\"")):
            with self.subTest(problemas):
                dados = com(poe("problemas", valor=problemas))
                [erro] = C.validar_estrutura(dados)
                self.assertIn(f"L99: `problemas[{item}]` tem de ser ", erro)
                self.assertIn(forma, erro)
                if Draft202012Validator:
                    self.assertFalse(Draft202012Validator(C.carregar()).is_valid(dados))
        self.assertEqual(C.validar_estrutura(com(poe("problemas", valor=["PCR 180 => 90", "=> foco", "=> E. coli"]))), [])

    def test_contrato_antigo_diz_o_que_mudar(self):
        def antigo(l, d):
            del d["meta"]["contrato"]
            l["dispositivos"] = "CVC VJID 01/01  ·  SVD 30/12"
            for campo in ("problemas", "historia", "antecedentes", "muc", "uso", "exames_complementares", "fontes"):
                del l[campo]
        erros = C.validar_estrutura(com(antigo))
        for trecho in ("o contrato do JSON mudou", "\"contrato\": 2", "gerador/schema-plantao.md"):
            self.assertIn(trecho, erros[0])
        txt = "\n".join(erros)
        self.assertIn("L99: `dispositivos` tem de ser lista de dispositivos", txt)
        for campo in ("problemas", "historia", "antecedentes", "muc", "uso", "exames_complementares", "fontes"):
            self.assertIn(f"L99: falta `{campo}`", txt)
        for versao in (1, "2", None, True):
            with self.subTest(versao=versao):
                erros = C.validar_estrutura(com(lambda l, d: d["meta"].update(contrato=versao)))
                self.assertEqual(len(erros), 1, erros)
                self.assertIn("o contrato do JSON mudou", erros[0])

    def test_campo_que_mudou_de_nome_diz_o_novo(self):
        for campo, trecho in (("diagnostico", "`hd`"), ("peso", "`peso_kg` e `altura_cm`"),
                              ("uso_nao_lido", "`uso`"), ("laboratorio_anterior", "`laboratorio`"),
                              ("documento", "`fontes.blocos_fixos`")):
            with self.subTest(campo):
                [erro] = C.validar_estrutura(com(poe(campo, valor=["x"])))
                self.assertIn(f"`{campo}` está fora do contrato: ", erro)
                self.assertIn(trecho, erro.split("contrato: ")[1])

    def test_campo_de_linhas_aceita_texto_com_quebras(self):  # motor.preparar separa as linhas
        self.assertEqual(C.validar_estrutura(com(lambda l, d: l.update(laboratorio="\n".join(l["laboratorio"])))), [])

    def test_dia_de_uti_escrito_ou_pela_admissao(self):
        self.assertEqual(C.validar_estrutura(com(lambda l, d: l.pop("dia_uti"))), [])
        [erro] = C.validar_estrutura(com(lambda l, d: (l.pop("dia_uti"), l.pop("admissao_uti"))))
        self.assertIn("falta `dia_uti` ou falta `admissao_uti`", erro)

    def test_json_que_nao_e_plantao_nao_quebra(self):
        for dados in (None, [], "x", 3, {}, {"meta": [], "leitos": {}}, {"meta": {"contrato": 2}, "leitos": []},
                      {"meta": {"contrato": 2}, "leitos": ["x", None]}):
            with self.subTest(dados):
                self.assertTrue(C.validar_estrutura(dados))


def com_os_blocos_de(lido):
    """O exemplo com os blocos lidos no lugar dos dele: o que o leitor não trouxe fica de fora."""
    def mudar(leito, _):
        for campo in EA.NO_CONTRATO:
            leito.pop(campo, None)
        leito["fontes"].pop("blocos_fixos")
        novos = EA.para_o_contrato(lido)
        leito["fontes"].update(novos.pop("fontes"))
        leito.update(novos)
    return com(mudar)


class LeitorNoContrato(unittest.TestCase):
    """O que evolucao_anterior.ler devolve entra no JSON do plantão como está."""
    maxDiff = None

    def test_blocos_lidos_passam_na_validacao(self):
        for arquivo in (GOLDEN, ANTERIOR):
            leitos, _ = EA.ler(EA.linhas_do_arquivo(arquivo))
            with self.subTest(arquivo.name):
                self.assertEqual(leitos["99"]["uso_nao_lido"], [])
                self.assertEqual(V.validar(com_os_blocos_de(leitos["99"])), ([], []))

    def test_documento_sem_data_passa_na_validacao(self):
        linhas = EA.linhas_do_arquivo(GOLDEN)
        i = next(i for i, x in enumerate(linhas) if x.startswith("EVOLUÇÃO"))
        linhas[i] = linhas[i].rsplit(" ", 1)[0]
        leitos, avisos = EA.ler(linhas)
        self.assertEqual(avisos, ["L99: sem a data do documento anterior"])
        self.assertEqual(V.validar(com_os_blocos_de(leitos["99"])),
                         ([], ["L99: \"?\" em `fontes`: evolução (data)"]))

    def test_para_o_contrato_leva_so_o_que_o_plantao_copia(self):
        lido = EA.ler(EA.linhas_do_arquivo(ANTERIOR))[0]["07"]
        leito = EA.para_o_contrato(lido)
        self.assertEqual(leito.pop("fontes"), {"blocos_fixos": {"documento": "evolução", "data": "01/01/26"}})
        self.assertEqual(leito, {c: v for c, v in lido.items() if c not in (
            "documento", "data", "uso_nao_lido", "laboratorio_anterior", "impressao_anterior")})
        self.assertLessEqual(set(leito), set(C.carregar()["$defs"]["leito"]["properties"]))
        leito["uso"]["dva"].append("Noradrenalina")  # é cópia: o que o plantão muda não volta para a leitura
        self.assertEqual(lido["uso"]["dva"], [])

    def test_item_do_uso_que_o_leitor_nao_leu_e_o_unico_que_o_validador_cobra(self):
        """O leito 07 traz "TNE: 40 ml/h": o leitor avisa e não decide; o plantão só gera com o item escrito."""
        leitos, avisos = EA.ler(EA.linhas_do_arquivo(ANTERIOR))
        lido = leitos["07"]
        self.assertEqual(lido["uso_nao_lido"], ["TNE: 40 ml/h"])
        self.assertTrue(any("TNE: 40 ml/h" in a for a in avisos), avisos)
        erros, _ = V.validar(com_os_blocos_de(lido))
        self.assertEqual(len(erros), 1, erros)
        self.assertIn("L99: falta `uso.tne`", erros[0])
        lido["uso"]["tne"] = True
        self.assertEqual(V.validar(com_os_blocos_de(lido))[0], [])

    def test_blocos_lidos_do_golden_reescrevem_o_golden(self):
        leitos, avisos = EA.ler(EA.linhas_do_arquivo(GOLDEN))
        self.assertEqual(avisos, [])
        preparado, _ = motor.preparar(com_os_blocos_de(leitos["99"]))
        self.assertEqual(motor.build(preparado)[0].splitlines(), GOLDEN.read_text(encoding="utf-8").splitlines())


class PalavrasDoEsquema(unittest.TestCase):
    """O validador cobre um subconjunto do JSON Schema: palavra que ele não conhece passaria calada."""

    def test_esquema_so_usa_o_que_o_validador_cobre(self):
        fora = set()

        def ver(esquema):
            fora.update(set(esquema) - C.PALAVRAS)
            for chave in ("properties", "$defs"):
                for filho in esquema.get(chave, {}).values():
                    ver(filho)
            for chave in ("oneOf", "anyOf", "prefixItems"):
                for filho in esquema.get(chave, []):
                    ver(filho)
            for chave in ("items", "additionalProperties"):
                if isinstance(esquema.get(chave), dict):
                    ver(esquema[chave])
        ver(C.carregar())
        self.assertEqual(fora, set())


@unittest.skipUnless(Draft202012Validator, "sem jsonschema")
class IgualAoJsonschema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.referencia = Draft202012Validator(C.carregar())

    def confere(self, dados):
        self.assertEqual(C.validar_estrutura(dados) == [], self.referencia.is_valid(dados))

    def test_esquema_valido(self):
        Draft202012Validator.check_schema(C.carregar())

    def test_mesmo_veredito_nos_certos_e_nos_12_errados(self):
        self.assertTrue(self.referencia.is_valid(EXEMPLO))
        completo = com(lambda l, d: l.update(copy.deepcopy(BLOCOS)))
        self.assertTrue(self.referencia.is_valid(completo))
        self.assertEqual(len(ERRADOS), 12)
        for caso, (mudar, _) in ERRADOS.items():
            with self.subTest(caso):
                self.assertFalse(self.referencia.is_valid(com(mudar)))
                self.confere(com(mudar))

    def test_mesmo_veredito_trocando_cada_valor(self):
        """Cada valor do exemplo completo trocado por um de cada tipo, e cada chave tirada."""
        completo = com(lambda l, d: (l.update(copy.deepcopy(BLOCOS)), d["meta"].update(horas_balanco=12)))

        def caminhos(v, atual=()):
            for k, filho in (v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ()):
                yield atual + (k,)
                yield from caminhos(filho, atual + (k,))

        def repetido(caminho):  # de cada série, uma hora; de cada lista, o primeiro item (dispositivo: todos)
            return any(isinstance(p, str) and p.isdigit() and p != "07" or isinstance(p, int) and p
                       and "dispositivos" not in caminho for p in caminho)
        for caminho in [c for c in caminhos(completo) if not repetido(c)]:
            for novo in (None, True, 2, 2.0, 30.5, "x", "", "01/01/26", [], ["x"], {}, {"x": 1}, "TIRAR"):
                dados = copy.deepcopy(completo)
                alvo = dados
                for passo in caminho[:-1]:
                    alvo = alvo[passo]
                if novo == "TIRAR":
                    del alvo[caminho[-1]]
                else:
                    alvo[caminho[-1]] = novo
                with self.subTest(caminho=caminho, novo=novo):
                    self.confere(dados)


class LerArquivo(unittest.TestCase):
    def test_arquivo_que_nao_e_json_diz_a_linha(self):
        casos = ((b'{"meta": {"contrato": 2},\n "leitos": [,]}', "linha 2, coluna 13"), (b'{"meta": "\xe7"}', "UTF-8"))
        for conteudo, onde in casos:
            for programa in ("gerar_docx.py", "validar.py"):
                with self.subTest(onde=onde, programa=programa), tempfile.TemporaryDirectory() as tmp:
                    arq = Path(tmp) / "plantao.json"
                    arq.write_bytes(conteudo)
                    r = subprocess.run([sys.executable, "-B", str(RAIZ / "gerador" / programa), str(arq)], cwd=tmp,
                                       capture_output=True, text=True)
                    self.assertEqual(r.returncode, 2, r.stderr)
                    self.assertIn("ERRO: o arquivo não é JSON válido", r.stderr)
                    self.assertIn(onde, r.stderr)
                    self.assertNotIn("Traceback", r.stderr)


class Guia(unittest.TestCase):
    def test_tabela_traz_todos_os_campos(self):
        tabela = C.tabela_de_campos()
        for linha in ("| `contrato` | 2 | sim |", "| `problemas` | lista de textos | sim |",
                      "| `dispositivos[].troca.data` |", "| `uso.antibioticos[].inicio` |",
                      "| `fontes.blocos_fixos.documento` | \"evolução\" ou \"admissão\" | sim |",
                      "| `internacao` | texto preenchido |  |", "| `infusoes` |"):
            self.assertIn(linha, tabela)
        esquema = C.carregar()
        for objeto in (esquema["$defs"]["meta"], esquema["$defs"]["leito"], esquema["$defs"]["ficha"]):
            for campo, regra in objeto["properties"].items():
                self.assertIn(f"| `{campo}` |", tabela)
                self.assertTrue(regra.get("description"), f"{campo} sem descrição")

    def test_guia_em_dia_com_o_esquema(self):
        self.assertIn(C.tabela_de_campos(), GUIA.read_text(encoding="utf-8"))

    def test_comando_reescreve_so_a_tabela(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "guia.md"
            copia.write_text("antes\n<!-- campos:início -->\nvelha\n<!-- campos:fim -->\ndepois\n", encoding="utf-8")
            C.atualizar_guia(copia)
            txt = copia.read_text(encoding="utf-8")
            self.assertTrue(txt.startswith("antes\n<!-- campos:início -->\n"))
            self.assertTrue(txt.endswith("\n<!-- campos:fim -->\ndepois\n"))
            self.assertIn(C.tabela_de_campos(), txt)
            self.assertNotIn("velha", txt)
            sem_marca = Path(tmp) / "outro.md"
            sem_marca.write_text("sem marca\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                C.atualizar_guia(sem_marca)

    def test_doc_de_novo_nao_muda_o_guia(self):
        antes = GUIA.read_bytes()
        r = subprocess.run([sys.executable, "-B", str(RAIZ / "gerador" / "contrato.py"), "--doc"],
                           capture_output=True, text=True, cwd=tempfile.gettempdir())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(GUIA.read_bytes(), antes)


if __name__ == "__main__":
    unittest.main()
