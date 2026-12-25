# -*- coding: utf-8 -*-
"""O leitor, os blocos fixos e a gramática contra as evoluções reais dele, pela porta de `acervo.py`:
    PLANTAO_REAL=<pasta do plantão ou com vários> python3 -m unittest tests.test_plantao_real -v
`Pasta` cobra a estrutura (arquivo de trava, arquivo que não abre, pasta vazia) e roda sempre."""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acervo  # noqa: E402
from acervo import com_acervo  # noqa: E402
import conferir_real as CR  # noqa: E402
import evolucao_anterior as EA  # noqa: E402

ATB_EM_USO = r"^Antibióticos: Sim - (.+?) \((?:DI: |D\d+, I: )?(\d\d/\d\d/\d\d) - Atual\)\.?\s*$"


def rodar(*args):
    """(código de saída, o que saiu na tela)."""
    tela = io.StringIO()
    with contextlib.redirect_stdout(tela):
        codigo = CR.main([str(a) for a in args])
    return codigo, tela.getvalue()


def numero(linhas, padrao):
    """O número da primeira linha que casa."""
    return next(i for i, x in enumerate(linhas, start=1) if re.search(padrao, x))


class NaPasta(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)

    def conferir(self, linhas, nome="evolucoes.txt"):
        acervo.gravar(linhas, self.pasta, nome)
        return CR.conferir(self.pasta)[0]


class Pasta(NaPasta):
    def test_arquivo_de_trava_e_ignorado(self):
        for nome in ("~$evolucoes.docx", "～$evolucoes.docx", ".~lock.evolucoes.docx#", ".~lock.evolucoes.docx"):
            (self.pasta / nome).touch()
        self.assertEqual(CR.documentos(self.pasta), [])
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertNotIn("evolucoes", tela)

    def test_arquivo_que_nao_abre_e_listado_sem_derrubar(self):
        (self.pasta / "19-12-26-uti2").mkdir()
        (self.pasta / "19-12-26-uti2" / "evolucoes.docx").write_bytes(b"\x00")
        (self.pasta / "20-12-26-uti2-prescricao.docx").touch()
        self.assertEqual([(d.arquivo, d.abre, d.leitos) for d in CR.documentos(self.pasta)],
                         [("19-12-26-uti2/evolucoes.docx", False, []), ("20-12-26-uti2-prescricao.docx", False, [])])
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 0)
        self.assertIn("19-12-26-uti2/evolucoes.docx: não abre", tela)
        self.assertIn("20-12-26-uti2-prescricao.docx: não abre", tela)

    def test_evolucao_sem_leitura_reprova_de_20_12_em_diante(self):
        for pasta, codigo in (("19-12-26-uti2", 0), ("20-12-26-uti2", 1), ("uti2", 1)):
            for nome in ("evolucoes.txt", "admissao.txt"):
                with self.subTest(pasta, nome=nome):
                    arquivo = acervo.gravar(["texto sem cabeçalho de leito"], self.pasta / pasta, nome)
                    saiu, tela = rodar(self.pasta)
                    self.assertEqual(saiu, codigo)
                    self.assertIn(f"{pasta}/{nome}: sem leito de evolução ou admissão", tela)
                    arquivo.unlink()

    def test_evolucao_sem_leitura_e_sem_data_no_nome_vale_a_do_comeco_do_texto(self):
        for data, codigo in (("19/12/2026", 0), ("20/12/2026", 1)):
            with self.subTest(data):
                acervo.gravar(["Evolução noturna", f"UTI 2 - {data}"], self.pasta)
                self.assertEqual(rodar(self.pasta)[0], codigo)

    def test_pasta_sem_evolucao(self):
        self.assertEqual(rodar(self.pasta)[0], 1)
        acervo.gravar(["texto"], self.pasta, "labs.txt")
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertIn("Nada para conferir", tela)


class Porta(unittest.TestCase):
    """`acervo.alterar`, em linhas sem dado clínico."""

    def test_tira_ou_troca_a_primeira_linha_que_casa_numa_copia(self):
        linhas = ["um 1", "dois 2", "dois 3"]
        self.assertEqual(acervo.alterar(linhas, tirar="^dois"), ["um 1", "dois 3"])
        self.assertEqual(acervo.alterar(linhas, trocar=(r"^(dois) (\d)", r"\2\n\1")), ["um 1", "2", "dois", "dois 3"])
        self.assertEqual(linhas, ["um 1", "dois 2", "dois 3"])

    def test_alteracao_que_nao_acha_a_linha_e_erro(self):
        with self.assertRaises(LookupError):
            acervo.alterar(["um"], tirar="dois")


@com_acervo
class Acervo(unittest.TestCase):
    """Os documentos como ele escreveu."""

    def cada(self, **filtro):
        for r in acervo.leitos(**filtro):
            with self.subTest(arquivo=r.arquivo, leito=r.leito):
                yield r

    def test_nenhum_arquivo_derruba_a_conferencia(self):
        self.assertTrue(acervo.arquivos())
        self.assertEqual([d.arquivo for d in acervo.documentos() if d.exigido and d.clinico and not d.leitos], [])

    def test_nenhuma_linha_se_perde(self):
        for r in self.cada():
            self.assertEqual([n for n, _ in r.perdidas], [])

    def test_blocos_fixos_no_contrato_de_20_12_em_diante(self):
        for r in self.cada(exigidos=True):
            self.assertEqual(len(r.contrato), 0)

    def test_blocos_fixos_iguais_de_20_12_em_diante(self):
        for r in self.cada(exigidos=True):
            self.assertEqual({b.nome: [n for n, _ in b.diferentes] for b in r.blocos if not b.igual}, {})
            self.assertTrue(r.fixos_iguais, "nenhum bloco fixo reconhecido")

    def test_sinais_vitais_e_laboratorio_na_gramatica_de_20_12_em_diante(self):
        """O que o motor escreve passa inteiro. O texto livre dele (exame, eventos, impressão, plano) só é listado."""
        for r in self.cada(exigidos=True):
            self.assertEqual([(secao, motivo, n) for secao, motivo, n, _ in r.recusadas], [])
            if r.documento == "evolução":  # a admissão não tem as duas seções
                self.assertTrue(all(r.do_dia.get(s) for s in CR.gramatica.DO_MOTOR), r.do_dia)

    def test_par_de_dias_so_com_o_mesmo_leito_o_mesmo_nome_e_datas_seguidas(self):
        for p in acervo.pares():
            with self.subTest(p.seguinte.arquivo, leito=p.leito):
                self.assertEqual({p.anterior.leito, p.seguinte.leito}, {p.leito})
                self.assertTrue(p.anterior.lido["nome"])
                self.assertEqual(EA._norm(p.anterior.lido["nome"]) == EA._norm(p.seguinte.lido["nome"]), True)
                self.assertEqual((p.seguinte.data - p.anterior.data).days, 1)


@com_acervo
class RegistroAlterado(NaPasta):
    """Um registro real com uma alteração: o que a conferência acusa e o que ela só lista."""

    def alterado(self, padrao, novo, nome="evolucoes.txt", **filtro):
        """(Leito conferido, número da linha alterada, código de saída) do primeiro registro com a linha."""
        filtro = {"exigidos": True, "documento": "evolução", **filtro}
        origem = acervo.com_a_forma(padrao, **filtro)
        self.linhas = acervo.registro(origem, trocar=(padrao, novo))
        [r] = self.conferir(self.linhas, nome)
        return r, numero(acervo.registro(origem), padrao), rodar(self.pasta)[0]

    def diferentes(self, r):
        return {b.nome: [n for n, _ in b.diferentes] for b in r.blocos if not b.igual}

    def test_o_registro_sem_alteracao_passa(self):
        for origem in acervo.leitos(exigidos=True):
            with self.subTest(arquivo=origem.arquivo, leito=origem.leito):
                [r] = self.conferir(acervo.registro(origem))
                self.assertTrue(r.certo)
                self.assertEqual(rodar(self.pasta)[0], 0)

    def test_o_que_o_motor_escreve_de_outro_jeito_sai_listado_com_o_motivo(self):
        for padrao, novo, bloco, motivo in (
                (r"^(EVOLUÇÃO \w+) (UTI \d) (\d\d/\d\d/\d\d)\s*$", r"\1 \3 - \2", "cabeçalho", "ordem do título"),
                (r"(\d\d/\d\d/\d\d)\s*$", r"\1.", "cabeçalho", "ponto final"),
                (r"^(Paciente .*, em )(\d+[º°])", r"\g<1>0\2", "abertura", "dia de UTI"),
                (r"^1\. ", "1.\t ", "abertura", "espaço"),
                (r"^(IOT - Não)\.?\s*$", r"\1 .", "dispositivos", "espaço"),
                (r"^(TNE: \w+)\.\s*$", r"\1", "uso", "ponto final"),
                (ATB_EM_USO, r"Antibióticos: Sim - \1 (DI: \2 - Atual)", "uso", "D do antibiótico")):
            with self.subTest(motivo, bloco=bloco):
                r, n, codigo = self.alterado(padrao, novo)
                [motivos] = [m for b in r.blocos if b.nome == bloco for x, _, m in b.refeitas if x == n]
                self.assertIn(motivo, motivos)
                self.assertEqual((r.fixos_iguais, codigo), (True, 0))

    def test_titulo_com_texto_a_mais_e_diferente(self):
        for novo in (r"\g<0> REVISADA", r"\g<0> (2)", r"EVOLUÇÃO MÉDICA \1"):
            with self.subTest(novo):
                r, n, codigo = self.alterado(r"^EVOLUÇÃO ([^\n]*\S)", novo)
                self.assertEqual((self.diferentes(r), codigo), ({"cabeçalho": [n]}, 1))

    def test_d_do_antibiotico_que_a_origem_traz_e_conferido(self):
        r, n, codigo = self.alterado(ATB_EM_USO, r"Antibióticos: Sim - \1 (D99, I: \2 - Atual)")
        self.assertEqual((self.diferentes(r), r.perdidas, codigo), ({"uso": [n]}, [], 1))

    def test_linha_que_volta_diferente_da_o_numero_e_o_codigo_1(self):
        r, n, codigo = self.alterado(r"^(Drogas Vasoativas: )(?!Não)", r"\g<1>2 ")
        self.assertEqual((self.diferentes(r), [x for x, _ in r.perdidas], codigo), ({"uso": [n]}, [], 1))
        self.assertRegex(rodar(self.pasta)[1], rf"uso: \d+ de \d+ idênticas.*; diferente: linha {n}\b")

    def test_erro_de_contrato_reprova_de_20_12_em_diante(self):
        r, _, codigo = self.alterado(r"^IOT - Não\.?\s*$", "IOT - Sim (35/13/26)")
        self.assertEqual((len(r.contrato), r.fixos_iguais, r.perdidas, codigo), (1, True, [], 1))
        self.assertIn("dispositivos", r.contrato[0])

    def test_linha_do_motor_que_a_gramatica_recusa_reprova_de_20_12_em_diante(self):
        for padrao, novo, secao, motivo in ((r"^(UR: .*?) \| (CR: )", r"\1 ; \2", "laboratório", "forma"),
                                            (r"^Dieta: ", r"\n\g<0>", "sinais vitais e balanço", None),
                                            (r"^(Dieta: .*)", r"\1\n\1", "sinais vitais e balanço", "ordem")):
            with self.subTest(secao, motivo=motivo):
                r, n, codigo = self.alterado(padrao, novo)
                n += motivo == "ordem"  # a linha repetida é a de baixo
                self.assertEqual(([(s, m, x) for s, m, x, _ in r.recusadas], codigo),
                                 ([(secao, motivo, n)], 1) if motivo else ([], 0))

    def test_texto_livre_em_outra_forma_e_listado_sem_mudar_o_codigo(self):
        r, n, codigo = self.alterado(r"^- Sistema Digestório:", "- TGI:")
        self.assertIn(("exame físico", n), [(s, x) for s, _, x, _ in r.listadas])
        self.assertEqual((r.certo, codigo), (True, 0))

    def test_documento_de_antes_de_20_12_2026_so_lista(self):
        origem = acervo.com_a_forma(r"^Drogas Vasoativas: (?!Não)", exigidos=True)
        linhas = acervo.registro(origem, trocar=(r"^(EVOLUÇÃO .*)\d\d/\d\d/\d\d", r"\g<1>19/12/26"))
        linhas = acervo.alterar(linhas, trocar=(r"^(Drogas Vasoativas: )", r"\g<1>2 "))
        linhas = acervo.alterar(linhas, trocar=(r"^(UR: .*?) \| (CR: )", r"\1 ; \2"))
        [r] = self.conferir(linhas)
        self.assertEqual((r.exigido, r.fixos_iguais, len(r.recusadas), r.perdidas), (False, False, 1, []))
        self.assertEqual(rodar(self.pasta)[0], 0)

    def test_linha_que_o_leitor_perde_aparece_em_qualquer_data(self):
        """O leitor que devolve um valor diferente do escrito, ou que larga a linha, reprova também o formato antigo."""
        origem = acervo.com_a_forma(r"^CVC - Sim", documento="evolução", exigidos=True)
        ler, dia = EA.ler, f"{origem.data:%d/%m/%y}"
        estragos = {
            r"^- Sistema CardioVascular": lambda l: l["exame_fisico"].remove(
                next(x for x in l["exame_fisico"] if "CardioVascular" in x)),
            r"^H\w+:": lambda l: l["historia"].clear(),
            r"^Paciente .* dia de": lambda l: l.update(admissao_uti=f"{origem.data:%d/%m/%Y}"),
            r"^IOT - ": lambda l: l["dispositivos"].pop(0),
            r"^CVC - Sim": lambda l: l["dispositivos"][1].update(inicio=dia),
            r"^Antibióticos:": lambda l: l["uso"]["antibioticos"][0].update(inicio=dia),
            r"^Sedação:": lambda l: l["uso"].update(sedacao=["?"]),
            r"^NPT:": lambda l: l["uso"].update(npt=True),
            r"^Peso": lambda l: l.update(peso_kg=l["peso_kg"] + 1)}
        for titulo in ("20/12/26", "19/12/26"):
            linhas = acervo.registro(origem, trocar=(r"^(EVOLUÇÃO .*)\d\d/\d\d/\d\d", rf"\g<1>{titulo}"))
            for padrao, estragar in estragos.items():
                def estragado(*args):
                    leitos, avisos = ler(*args)
                    estragar(leitos[origem.leito])
                    return leitos, avisos
                with self.subTest(padrao, titulo=titulo), mock.patch.object(EA, "ler", estragado):
                    [r] = self.conferir(linhas)
                    self.assertEqual([n for n, _ in r.perdidas], [numero(linhas, padrao)])
                    self.assertEqual(rodar(self.pasta)[0], 1)

    def test_leito_sem_bloco_reconhecido_reprova(self):
        inteiro, outro = acervo.leitos("evolução", exigidos=True)[:2]
        exame = next(x for x in acervo.registro(outro) if x.startswith("- "))
        linhas = acervo.registro(inteiro)
        r, vazio = self.conferir([*linhas, acervo.registro(outro)[0], exame, exame])
        n = len(linhas) + 1
        self.assertEqual((r.perdidas, [x for x, _ in vazio.perdidas]), ([], [n + 1, n + 2]))
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertIn(f"linhas sem destino: linhas {n + 1}, {n + 2}", tela)

    def test_leito_repetido_e_conferido_nas_duas_vezes(self):
        origem = acervo.com_a_forma(r"^IOT - Não", documento="evolução", exigidos=True)
        com_defeito = acervo.registro(origem, trocar=(r"^Sedação: ", "Sedação: 2 "))
        self.assertEqual([(r.leito, r.fixos_iguais) for r in self.conferir(com_defeito + acervo.registro(origem))],
                         [(origem.leito, False), (origem.leito, True)])

    def test_documento_exigido_sem_bloco_fixo_reprova(self):
        linhas = acervo.registro(acervo.leitos("evolução", exigidos=True)[0])
        [r] = self.conferir(linhas[:2] + linhas[numero(linhas, r"^Sinais vitais") - 1:])
        self.assertEqual((r.exigido, r.tem_fixos, r.fixos_iguais), (True, False, False))
        codigo, tela = rodar(self.pasta)
        self.assertEqual(codigo, 1)
        self.assertIn("nenhum bloco fixo reconhecido", tela)

    def test_documento_sem_data_no_titulo_usa_a_do_nome(self):
        origem = acervo.leitos("evolução", exigidos=True)[0]
        dia = f"{origem.data:%d-%m-%y}"
        linhas = acervo.registro(origem, trocar=(r"\s*\d\d/\d\d/\d\d\s*$", ""))
        for nome, data, exigido in (("19-12-26-uti2/evolucoes.txt", "19-12-26", False),
                                    (f"19-12-26-uti2/outputs/{dia}-evolucoes.txt", dia, True),
                                    (f"{dia}-uti2/19-12-26-uti2/inputs/evolucoes.txt", "19-12-26", False),
                                    ("35-13-26-uti2/evolucoes.txt", None, True), ("evolucoes.txt", None, True)):
            with self.subTest(nome):
                [r] = self.conferir(linhas, nome)
                self.assertEqual((r.data and f"{r.data:%d-%m-%y}", r.exigido), (data, exigido))
                # sem data nenhuma, o dia da abertura não vira data de admissão, e a linha fica sem destino
                self.assertEqual([n for n, _ in r.perdidas], [] if data else [numero(linhas, "^Paciente ")])
                self.assertEqual(rodar(self.pasta)[0], 1 if exigido else 0)
                (self.pasta / nome).unlink()

    def test_admissao_sem_data_no_titulo_usa_a_do_nome(self):
        origem = acervo.leitos("admissão", exigidos=True)[0]
        linhas = acervo.registro(origem, trocar=(r"^(ADMISSÃO UTI \d+).*", r"\1"))
        [r] = self.conferir(linhas, f"{origem.data:%d-%m-%y}-x/admissao.txt")
        self.assertEqual((r.documento, r.data, r.certo), ("admissão", origem.data, True))

    def test_a_data_do_titulo_vale_sobre_a_do_nome(self):
        origem = acervo.leitos("evolução", exigidos=True)[0]
        [r] = self.conferir(acervo.registro(origem), "19-12-26-uti2/19-12-26-evolucoes.txt")
        self.assertEqual((r.data, r.exigido), (origem.data, True))

    def test_a_tela_sai_sem_o_texto_do_paciente(self):
        for origem in acervo.leitos(exigidos=True):
            linhas = acervo.registro(origem)
            self.conferir(linhas)
            tela = rodar(self.pasta)[1]
            for n, linha in enumerate(linhas, start=1):
                if len(linha.split()) > 3 and not linha.strip().endswith(":"):
                    with self.subTest(arquivo=origem.arquivo, leito=origem.leito, linha=n):
                        self.assertFalse(linha.strip() in tela)

    def test_a_tela_so_mostra_a_linha_com_a_opcao(self):
        self.alterado(r"^Sedação: Não\.?\s*$", "Sedação: 2 Não.")
        self.assertNotIn("Sedação: 2", rodar(self.pasta)[1])
        self.assertIn("Sedação: 2 Não.", rodar(self.pasta, "--texto")[1])

    def test_resumo_por_arquivo_num_plantao_e_por_pasta_em_varios(self):
        um, outro = acervo.leitos("evolução", exigidos=True)[:2]
        for nomes, esperados in ((("inputs/a.txt", "outputs/b.txt"), ["inputs/a.txt", "outputs/b.txt", "total"]),
                                 (("a.txt", "20-12-26-x/b.txt"), ["20-12-26-x/b.txt", "a.txt", "total"]),
                                 (("19-12-26-x/inputs/a.txt", "19-12-26-x/outputs/b.txt"),
                                  ["19-12-26-x/inputs/a.txt", "19-12-26-x/outputs/b.txt", "total"]),
                                 (("inputs/a.txt", "20-12-26-x/outputs/b.txt"),
                                  ["20-12-26-x/outputs/b.txt", "inputs/a.txt", "total"]),
                                 (("19-12-26-x/inputs/a.txt", "20-12-26-x/outputs/b.txt"),
                                  ["19-12-26-x", "20-12-26-x", "total"])):
            with self.subTest(nomes):
                self.conferir(acervo.registro(um), nomes[0])
                self.conferir(acervo.registro(outro), nomes[1])
                resumo = rodar(self.pasta)[1].split("Resumo\n")[1]
                self.assertEqual(re.findall(r"^  (\S+)$", resumo, re.M), esperados)
                iguais = [int(x) for x in re.findall(r"blocos fixos: (\d+) idênticas", resumo)]
                self.assertEqual((sum(iguais[:-1]), len(iguais)), (iguais[-1], len(esperados)))
                for nome in nomes:
                    (self.pasta / nome).unlink()


@com_acervo
class ParDeDias(NaPasta):
    """A evolução de um dia e a mesma com a data e o dia de UTI do dia seguinte, em pastas de plantões diferentes."""

    def pares(self, *trocas):
        origem = acervo.leitos("evolução", exigidos=True)[0]
        linhas = acervo.registro(origem)
        for troca in trocas:
            linhas = acervo.alterar(linhas, trocar=troca)
        self.conferir(acervo.registro(origem, trocar=self.titulo(20)), "20-12-26-x/outputs/evolucoes.txt")
        acervo.gravar(linhas, self.pasta, "21-12-26-x/outputs/evolucoes.txt")
        return CR.conferir(self.pasta)[1]

    @staticmethod
    def titulo(dia):
        return r"^(EVOLUÇÃO .*)\d\d/\d\d/\d\d", rf"\g<1>{dia}/12/26"

    def test_mesmo_leito_mesmo_nome_e_dia_seguinte_em_outra_pasta(self):
        [par] = self.pares(self.titulo(21))
        self.assertEqual((par.anterior.arquivo, par.seguinte.arquivo),
                         ("20-12-26-x/outputs/evolucoes.txt", "21-12-26-x/outputs/evolucoes.txt"))

    def test_o_nome_vale_sem_a_caixa_e_sem_o_acento(self):
        origem = acervo.leitos("evolução", exigidos=True)[0]
        nome = EA._norm(origem.lido["nome"])
        [par] = self.pares(self.titulo(21), (r"^\d+ - .*", f"{origem.leito} - {nome.upper()}"))
        self.assertEqual(par.leito, origem.leito)

    def test_outro_nome_outro_leito_ou_outro_dia_nao_e_par(self):
        outro = acervo.leitos("evolução", exigidos=True)[1]
        for caso, trocas in {"nome": [self.titulo(21), (r"^(\d+ - ).*", rf"\g<1>{outro.lido['nome']}")],
                             "leito": [self.titulo(21), (r"^\d+ - ", f"{outro.leito} - ")],
                             "dois dias depois": [self.titulo(22)], "mesmo dia": [self.titulo(20)]}.items():
            with self.subTest(caso):
                self.assertEqual(len(self.pares(*trocas)), 0)

    def test_evolucao_seguinte_so_lista_o_que_ele_editou(self):
        [par] = self.pares(self.titulo(21), (r"^IOT - Não", "IOT - Não se aplica"))
        n = numero(acervo.registro(acervo.leitos("evolução", exigidos=True)[0]), "^IOT")
        self.assertEqual({b: (saiu, entrou) for b, _, saiu, entrou in par.blocos if saiu or entrou},
                         {"dispositivos": ([n], [n])})


@com_acervo
class FormatoAntigo(NaPasta):
    """O registro real reescrito nos títulos e nas formas de antes de 20/12/2026: o leitor devolve o mesmo valor, ou
    conserva o texto, e a conferência não acha linha perdida."""

    def reescrito(self, *trocas, **filtro):
        """(o que o leitor lia do primeiro registro com a primeira linha, o que ele lê do reescrito, avisos novos)."""
        origem = acervo.com_a_forma(trocas[0][0], **{"exigidos": True, "documento": "evolução", **filtro})
        linhas = acervo.registro(origem)
        antes, avisos_antes = EA.ler(linhas)
        for troca in trocas:
            linhas = acervo.alterar(linhas, trocar=troca)
        lidos, avisos = EA.ler(linhas)
        [r] = self.conferir(linhas)
        self.assertEqual([n for n, _ in r.perdidas], [])
        self.linhas = linhas
        return antes[origem.leito], lidos[origem.leito], [a for a in avisos if a not in avisos_antes]

    def bloco(self, titulo):
        """As linhas com texto embaixo do título, no registro reescrito."""
        inicio = numero(self.linhas, titulo)
        fim = next((i for i, x in enumerate(self.linhas) if i > inicio and re.match(r"[A-ZÀ-Ú][^:]*:\s*$", x)),
                   len(self.linhas))
        return [x.strip() for x in self.linhas[inicio - 1:fim] if x.strip()]

    def mesmo(self, antes, lido, *campos):
        for campo in campos:
            self.assertTrue(campo in antes and antes[campo] == lido.get(campo), f"campo {campo} mudou")

    def test_titulos_da_impressao_e_do_plano(self):
        for conduta in ("Conduta:", "Condutas:"):
            with self.subTest(conduta):
                antes, lido, avisos = self.reescrito((r"^Impressão / Problemas ativos:", "Impressão:"),
                                                     (r"^Plano terapêutico e Condutas:", conduta))
                self.mesmo(antes, lido, "impressao_anterior", "plano_anterior", "exame_fisico")
                self.assertEqual(len(avisos), 0)

    def test_texto_dos_titulos_antigos_e_conservado(self):
        for titulo in ("Evolução:", "Eventos 24 h:", "Terapias vigentes:", "#CONTROLES", "#CONTROLES:"):
            with self.subTest(titulo):
                antes, lido, avisos = self.reescrito((r"^Evolução / Eventos 24 h:", titulo))
                self.mesmo(antes, lido, "exame_fisico", "impressao_anterior", "plano_anterior")
                self.assertNotIn("texto_conservado", antes)
                self.assertTrue(lido["texto_conservado"] == self.bloco("^" + re.escape(titulo)))
                self.assertEqual(len(avisos), 0)

    def test_terapias_vigentes_depois_do_laboratorio(self):
        antes, lido, _ = self.reescrito((r"^Exame físico:", "Terapias vigentes:"))
        self.mesmo(antes, lido, "laboratorio_anterior")
        self.assertTrue(lido["texto_conservado"] == ["Terapias vigentes:", *antes["exame_fisico"]])

    def test_terapias_vigentes_num_leito_so_com_os_blocos_do_dia(self):
        inteiro, outro = acervo.leitos("evolução", exigidos=True)[:2]
        linhas = acervo.registro(outro, trocar=(r"^Laboratório:", "Terapias vigentes:"))
        linhas = linhas[:2] + linhas[numero(linhas, "^Sinais vitais") - 1:numero(linhas, "^Exame físico") - 1]
        _, r = self.conferir(acervo.registro(inteiro) + linhas)
        self.assertEqual((r.leito, [n for n, _ in r.perdidas]), (outro.leito, []))

    def test_formas_da_abertura(self):
        inteira = r"^Paciente de (\d+) anos, em (\d+)º dia de internação em UTI por quadro de:"
        for forma in (r"Paciente de \1 anos em \2° dia de internação em UTI por quadro de:",
                      r"Paciente \1 anos, em \2º dia de internação em UTI por quadro de:",
                      r"Paciente \1 anos, em \2 dia de internação em UTI por quadro de:",
                      r"Paciente de \1anos, em 0\2º dia de internação em UTI por quadro de:",
                      r"Paciente de \1 anos, em \2º dia em UTI por quadro de:"):
            with self.subTest(forma):
                antes, lido, avisos = self.reescrito((inteira, forma))
                self.mesmo(antes, lido, "problemas", "admissao_uti")
                self.assertEqual((lido.get("internacao"), len(avisos)), (None, 0))
        for forma, internacao in ((r"Paciente de \1 anos em \2° dia de internação UTI devido quadro de:",
                                   "internação UTI devido quadro de"),
                                  (r"Paciente de \1anos, em \2º dia de re-internação em UTI por quadro de:",
                                   "re-internação em UTI")):
            with self.subTest(forma):
                antes, lido, avisos = self.reescrito((inteira, forma))
                self.mesmo(antes, lido, "problemas", "admissao_uti")
                self.assertEqual((lido["internacao"], len(avisos)), (internacao, 0))

    def test_dispositivo_com_sim_minusculo_e_ponto_final(self):
        antes, lido, avisos = self.reescrito((r" - Sim \(((?:[^()]+ - )?\d\d/\d\d/\d\d)\)\.?\s*$", r" - sim (\1)."))
        self.mesmo(antes, lido, "dispositivos")
        self.assertEqual(len(avisos), 0)

    def test_dispositivos_em_uma_linha(self):
        origem = acervo.com_a_forma(r"^CVC - Sim \(", exigidos=True, documento="evolução")
        linhas = acervo.registro(origem)
        titulo = numero(linhas, "^Dispositivos:") - 1
        fim = next(i for i in range(titulo, len(linhas)) if not linhas[i].strip())
        numa_so = "DISPOSITIVOS: " + "; ".join(x.strip().rstrip(" .") for x in linhas[titulo + 1:fim])
        [r] = self.conferir([*linhas[:titulo], numa_so, *linhas[fim:]])
        self.assertTrue(r.lido["dispositivos"] == origem.lido["dispositivos"])
        self.assertEqual([n for n, _ in r.perdidas], [])

    def test_dispositivos_em_uma_linha_no_meio_dos_antecedentes(self):
        """O que vem depois da linha volta a ser dos antecedentes, e volta igual."""
        origem = acervo.com_a_forma(r"^CVC - Sim \(", exigidos=True, documento="evolução")
        [r] = self.conferir(acervo.registro(origem, trocar=(r"^(AP: .*)", rf"DISPOSITIVOS: {self.cvc(origem)}\n\1")))
        antecedentes = next(b for b in r.blocos if b.nome == "antecedentes")
        self.assertEqual((antecedentes.igual, [n for n, _ in r.perdidas]), (True, []))

    def test_peso_e_dispositivos_embaixo_de_um_titulo_antigo(self):
        origem = acervo.com_a_forma(r"^CVC - Sim \(", exigidos=True, documento="evolução")
        peso = next(x.strip() for x in acervo.registro(origem) if x.startswith("Peso"))
        for linha in (peso, f"Dispositivos: {self.cvc(origem)}"):
            linhas = acervo.registro(origem, tirar=r"^Peso")
            [r] = self.conferir(acervo.alterar(linhas, trocar=(r"^Evolução / Eventos 24 h:", f"Evolução:\n{linha}")))
            with self.subTest(linha.split(":")[0]):
                self.assertTrue(r.lido["peso_kg"] == origem.lido["peso_kg"] if linha == peso
                                else self.cvc(origem) in r.lido["dispositivos"])
                self.assertEqual([n for n, _ in r.perdidas], [])

    @staticmethod
    def cvc(origem):
        """O CVC do registro com o sítio e o dia, sem o "Sim" nem o ano."""
        linha = next(x for x in acervo.registro(origem) if x.startswith("CVC - Sim ("))
        return re.sub(r"^CVC - Sim \((\w+) - (\d\d/\d\d)/\d\d\)\.?\s*$", r"CVC \1 (\2)", linha)

    def test_dispositivos_em_uma_linha_fora_da_forma_ficam_um_por_linha_com_aviso(self):
        cvc = self.cvc(acervo.com_a_forma(r"^CVC - Sim \(", exigidos=True, documento="evolução"))
        _, lido, avisos = self.reescrito((r"^CVC - Sim \(", r"\g<0>"), (r"^Dispositivos:\s*$", f"DISPOSITIVOS: {cvc}; IOT"))
        self.assertTrue(lido["dispositivos"][:2] == [cvc, "IOT"])
        self.assertEqual(len([a for a in avisos if "dispositivo fora da forma" in a]), 2)

    def test_formas_do_antibiotico(self):
        for forma in (r"Antibióticos: \1 (I: \2).", r"Antibióticos: Sim. \1 (\2 - Atual)", r"Antibióticos: \1 (\2)",
                      r"Antibióticos: Sim. \1 (I: \2).", r"Antibióticos: \1 (I: \2 - Atual)."):
            with self.subTest(forma):
                antes, lido, avisos = self.reescrito((ATB_EM_USO, forma))
                self.mesmo(antes, lido, "uso", "uso_nao_lido")
                self.assertEqual(len(avisos), 0)

    def test_dois_antibioticos_com_barra(self):
        dois = r"^Antibióticos: Sim - ([^()+]+?) \+ ([^()+]+?) \((\d\d/\d\d/\d\d) - Atual\)\s*$"
        for barra in (" / ", " // ", " e ", " + "):
            with self.subTest(barra):
                antes, lido, avisos = self.reescrito((dois, rf"Antibióticos: \1 (I: \3){barra}\2 (I: \3)."))
                self.mesmo(antes, lido, "uso", "uso_nao_lido")
                self.assertEqual(len(avisos), 0)

    def test_previos_com_a_barra_na_frente(self):
        antes, lido, avisos = self.reescrito((r"^\s*=> Prévios: (.+?) \+ (.+?) \((\S+) Apenas\)\.?\s*$",
                                              r"|=> Prévios:  \1 (\3 apenas); \2 (\3 apenas)"))
        self.mesmo(antes, lido, "uso", "uso_nao_lido")
        self.assertEqual(len(avisos), 0)

    def test_item_do_uso_fora_da_forma_ao_lado_de_itens_lidos(self):
        padrao = r"^Drogas Vasoativas: (?!Não)(\S+)\s*$"
        antes, lido, avisos = self.reescrito((padrao, r"Drogas Vasoativas: Sim \1 (dose)) || Sedação: Não"),
                                             (r"^Sedação: Não\.\s*$", ""))
        self.mesmo(antes, lido, "exame_fisico")
        self.assertEqual((lido["uso"]["sedacao"], "dva" in lido["uso"], len(lido["uso_nao_lido"]), len(avisos)),
                         ([], False, 1, 1))

    def test_peso_e_altura_em_linhas_separadas_ou_coladas(self):
        junta = r"^Peso: (\d+) kg \| Altura: (\d,\d\d) m\.?\s*$"
        for forma in (r"Peso: \1 kg\nAltura: \2 m", r"Peso: \1kgs Altura: \2", r"Peso: \1 kg Altura: \2"):
            with self.subTest(forma):
                antes, lido, avisos = self.reescrito((junta, forma.replace(r"\n", "\n")))
                self.mesmo(antes, lido, "peso_kg", "altura_cm", "antecedentes", "muc")
                self.assertEqual(len(avisos), 0)

    def test_peso_e_altura_em_linhas_separadas_voltam_separados(self):
        origem = acervo.com_a_forma(r"^Peso: \d+ kg \| Altura: \d,\d\d m", exigidos=True)
        cm = origem.lido["altura_cm"]
        [r] = self.conferir(acervo.registro(origem, trocar=(r"^(Peso: \d+ kg) \| Altura:.*", rf"\1\nAltura: {cm} cm")))
        self.assertTrue(r.fixos_iguais)

    def test_alergias_sem_texto_avisa(self):
        _, lido, avisos = self.reescrito((r"^(Alergias:|ALERGIAS:).*", r"\1"))
        self.assertNotIn("alergia", lido)
        self.assertEqual(len([a for a in avisos if "`alergia`" in a]), 1)

    def test_sinais_vitais_na_linha_do_titulo_depois_dos_exames(self):
        titulo = r"^(Sinais vitais.*balanço.*:)\s*$"
        origem = acervo.com_a_forma(titulo, exigidos=True)
        linhas = acervo.registro(origem)
        i = numero(linhas, titulo) - 1
        [r] = self.conferir([*linhas[:i], linhas[i].strip() + " " + linhas[i + 1], *linhas[i + 2:]])
        self.assertEqual([n for n, _ in r.perdidas], [])
        self.assertIn(("sinais vitais e balanço", "título", i + 1), [(s, m, n) for s, m, n, _ in r.recusadas])


if __name__ == "__main__":
    unittest.main()
