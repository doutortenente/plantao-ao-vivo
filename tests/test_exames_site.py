# -*- coding: utf-8 -*-
"""O comando `exames` (plantao_ao_vivo/exames/site.py): o pedido sai da pasta do plantão, a busca roda contra um site
de mentira (tests/fixtures/site_ficticio.js) e os arquivos gravados são os que a leitura, a ficha-cola e o banco usam.
Nenhum teste fala com o site de verdade: o endereço e as chaves do teste são sempre os do site de mentira.
Rodar: uv run pytest"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from plantao_ao_vivo.banco import carga
from plantao_ao_vivo.exames import labs_72h, site
from test_exames_terminal import EXIGIDO, MOTIVO
from test_pipelines import DADOS, RAIZ, kedro, pasta_com

SITE_FICTICIO = RAIZ / "tests" / "fixtures" / "site_ficticio.js"
USUARIO, SENHA = "medico_ficticio", "senha-ficticia-123"
PEDIDO = {"pacientes": [{"leito": "9", "nome": "Paciente Fictício da Silva", "desde": "2030-01-01"}],
          "ate": "2030-01-10", "referencia": "2030-01-10T15:00:00.000Z"}
LINHAS = ["HB: 9,30 g/dl | HT: 27,90 % | PLAQ: 250.000 /mm3", "LEUCO: 10.300 /mm3 (seg 81 % / bast 2 %)",
          "UR: 35,0 => 40,0 mg/dl | CR: 1,3 mg/dl | K: 4,1"]


def com_leito(**campos):
    """O exemplo com o leito mudado; campo com valor None sai do leito."""
    dados = copy.deepcopy(DADOS)
    for campo, valor in campos.items():
        if valor is None:
            dados["leitos"][0].pop(campo, None)
        else:
            dados["leitos"][0][campo] = valor
    return dados


class Pedido(unittest.TestCase):
    """De quem buscar: o labs-pedido.json ou os leitos do plantao.json. Paciente não se chuta."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)

    def erro(self, trecho):
        with self.assertRaises(site.Erro) as c:
            site.pedido_da_pasta(self.pasta)
        self.assertEqual(c.exception.codigo, 2)
        self.assertIn(trecho, str(c.exception))

    def test_o_arquivo_do_pedido_vale_como_esta(self):
        pasta_com(self.pasta)
        (self.pasta / "labs-pedido.json").write_text(json.dumps(PEDIDO), encoding="utf-8")
        self.assertEqual(site.pedido_da_pasta(self.pasta), (PEDIDO, [], "labs-pedido.json"))

    def test_sem_o_arquivo_os_leitos_do_plantao(self):
        pasta_com(self.pasta)
        self.assertEqual(site.pedido_da_pasta(self.pasta), (
            {"pacientes": [{"leito": "99", "nome": "PACIENTE FICTÍCIO DE EXEMPLO", "desde": "2025-12-30"}]}, [],
            "plantao.json"))

    def test_admissao_sem_ano_pega_o_ano_da_data_do_plantao(self):
        pasta_com(self.pasta, com_leito(admissao_uti="30/12"))
        self.assertEqual(site.pedido_da_pasta(self.pasta)[0]["pacientes"][0]["desde"], "2025-12-30")

    def test_sem_admissao_o_dia_de_uti_contado_da_data_do_plantao(self):
        for dia, desde in (("D3 UTI", "2025-12-30"), ("D1 UTI", "2026-01-01"), ("D40 UTI (D52 DH)", "2025-11-23")):
            with self.subTest(dia=dia):
                pasta_com(self.pasta, com_leito(admissao_uti=None, dia_uti=dia))
                self.assertEqual(site.pedido_da_pasta(self.pasta)[0]["pacientes"][0]["desde"], desde)

    def test_admissao_depois_do_plantao_nao_vale_e_cai_no_dia_de_uti(self):
        pasta_com(self.pasta, com_leito(admissao_uti="05/01/2026", dia_uti="D2 UTI"))
        self.assertEqual(site.pedido_da_pasta(self.pasta)[0]["pacientes"][0]["desde"], "2025-12-31")

    def test_leito_sem_nome_completo_ou_sem_admissao_fica_de_fora_com_aviso(self):
        dados = copy.deepcopy(DADOS)
        so_um_nome, sem_data = copy.deepcopy(dados["leitos"][0]), copy.deepcopy(dados["leitos"][0])
        so_um_nome.update(leito="01", nome="Fulano 2")
        sem_data.update(leito="02", admissao_uti=None, dia_uti="?")
        dados["leitos"] += [so_um_nome, sem_data]
        pasta_com(self.pasta, dados)
        pedido, avisos, _ = site.pedido_da_pasta(self.pasta)
        self.assertEqual([p["leito"] for p in pedido["pacientes"]], ["99"])
        self.assertEqual(avisos, ["L01: sem nome completo no plantao.json: exames não buscados",
                                  "L02: sem admissao_uti nem dia_uti no plantao.json: exames não buscados"])

    def test_nenhum_leito_com_nome_e_admissao_para(self):
        pasta_com(self.pasta, com_leito(nome="?"))
        self.erro("nenhum leito do plantao.json tem nome completo e admissão na UTI")

    def test_sem_pedido_e_sem_plantao_para_e_diz_o_formato(self):
        self.erro('"pacientes": [{"leito": "08", "nome": "NOME COMPLETO", "desde": "AAAA-MM-DD"}]')

    def test_json_quebrado_para(self):
        (self.pasta / "labs-pedido.json").write_text("{quebrado", encoding="utf-8")
        self.erro("não é um JSON legível")


class SerieDoSite(unittest.TestCase):
    def test_e_a_mesma_do_comando_de_sempre(self):
        v = lambda dia, sigla, valor, grupo: [f"2030-01-{dia}T03:00:00.000Z", sigla, valor, grupo]  # noqa: E731
        dados = {"pacientes": [{"leito": "09", "nome": "PACIENTE FICTICIO DA SILVA", "valores": [
            v("08", "HB", "9,60", "HEMOGRAMA"), v("09", "HB", "7,80", "HEMOGRAMA"), v("10", "HB", "8,30", "HEMOGRAMA"),
            v("10", "CR", "1,1", "CREATININA")]}]}
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "labs-site.json"
            arquivo.write_text(json.dumps(dados), encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "plantao_ao_vivo.exames.labs_72h", "--valores", str(arquivo),
                                "--json"], capture_output=True, text=True, timeout=120, cwd=RAIZ)
        self.assertEqual(r.returncode, 0, r.stderr)
        serie, avisos = labs_72h.serie_do_site(dados)
        self.assertEqual(serie, json.loads(r.stdout))
        self.assertEqual(serie["09"]["lab_titulo"], "LABORATÓRIO 08/01 => 09/01 => 10/01")
        self.assertEqual(avisos, [])


@unittest.skipUnless(EXIGIDO, MOTIVO)
class Comando(unittest.TestCase):
    """`kedro run --pipelines=exames`, como o operador roda, contra o site de mentira."""

    @classmethod
    def setUpClass(cls):
        cls.site = subprocess.Popen(["node", str(SITE_FICTICIO)], stdout=subprocess.PIPE, text=True)
        cls.addClassCleanup(cls.site.wait)
        cls.addClassCleanup(cls.site.kill)
        cls.addClassCleanup(cls.site.stdout.close)
        cls.endereco = f"http://127.0.0.1:{json.loads(cls.site.stdout.readline())['porta']}"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name) / "p"
        self.pasta.mkdir()

    def rodar(self, **ambiente):
        """O comando com o site de mentira no ambiente. Chave com valor None sai do ambiente."""
        novo = {"RESULTADOS_SITE": self.endereco, "RESULTADOS_USUARIO": USUARIO, "RESULTADOS_SENHA": SENHA,
                "RESULTADOS_CAMPOS": None, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1", **ambiente}
        limpo = {k: v for k, v in os.environ.items() if k not in novo}
        with mock.patch.dict(os.environ, {**limpo, **{k: v for k, v in novo.items() if v is not None}}, clear=True):
            return kedro(self.pasta, "--pipelines=exames")

    def arquivos(self):
        return sorted(str(p.relative_to(self.pasta)) for p in self.pasta.rglob("*") if p.is_file())

    def test_busca_le_e_grava_o_que_a_leitura_e_a_ficha_usam(self):
        (self.pasta / "labs-pedido.json").write_text(json.dumps(PEDIDO), encoding="utf-8")
        r = self.rodar()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("buscando PACIENTE FICTICIO DA SILVA", r.stderr)
        self.assertIn("Exames: 1 leito(s) do labs-pedido.json, 4 laudo(s) no site e 4 baixado(s) agora, em "
                      f"{self.pasta / 'labs-site.json'}", r.stderr)
        self.assertEqual(self.arquivos(), ["labs-pedido.json", "labs-site.json", "labs-site.txt", "labs72.err",
                                           "labs72.json", "preparo/laudos-lidos.json"])
        ficha = json.loads((self.pasta / "labs-site.json").read_text(encoding="utf-8"))
        paciente = ficha["pacientes"][0]
        self.assertEqual((paciente["leito"], paciente["nome"]), ("09", "PACIENTE FICTICIO DA SILVA"))
        self.assertEqual(paciente["laboratorio"][:3], LINHAS)
        painel = (self.pasta / "labs-site.txt").read_text(encoding="utf-8")
        for linha in LINHAS:
            self.assertIn(linha, painel)
        self.assertNotIn("JSON para o gerador", painel)
        # a série da ficha-cola é a que o comando de sempre tira do mesmo JSON, e o banco lê os mesmos valores
        serie = json.loads((self.pasta / "labs72.json").read_text(encoding="utf-8"))
        self.assertEqual(serie, labs_72h.serie_do_site(ficha)[0])
        self.assertEqual(list(serie), ["09"])
        self.assertTrue(serie["09"]["lab_titulo"].startswith("LABORATÓRIO "), serie)
        self.assertEqual((self.pasta / "labs72.err").read_text(encoding="utf-8"), "")
        do_banco, avisos = carga.exames_da_pasta(self.pasta, com_leito(leito="09", nome="Paciente Fictício da Silva"))
        self.assertEqual((sorted(do_banco), avisos), (["09"], []))
        self.assertEqual(sorted({sigla for _, valores, _ in do_banco["09"] for sigla in valores}),
                         sorted({sigla for _, sigla, _, _ in paciente["valores"]}))
        self.assertEqual(len(json.loads((self.pasta / "preparo" / "laudos-lidos.json").read_text(encoding="utf-8"))), 4)
        for arquivo in self.arquivos():
            self.assertNotIn(SENHA, (self.pasta / arquivo).read_text(encoding="utf-8"), arquivo)

        segunda = self.rodar()  # de novo: os laudos já lidos não são baixados outra vez, e o resultado é o mesmo
        self.assertEqual(segunda.returncode, 0, segunda.stderr)
        self.assertIn("4 laudo(s) no site e 0 baixado(s) agora", segunda.stderr)
        de_novo = json.loads((self.pasta / "labs-site.json").read_text(encoding="utf-8"))
        self.assertEqual(de_novo["pacientes"], ficha["pacientes"])

    def test_sem_o_arquivo_do_pedido_busca_os_leitos_do_plantao(self):
        pasta_com(self.pasta, com_leito(leito="9", nome="Paciente Fictício da Silva", admissao_uti="01/01/2026"))
        r = self.rodar()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Exames: 1 leito(s) do plantao.json, ", r.stderr)
        ficha = json.loads((self.pasta / "labs-site.json").read_text(encoding="utf-8"))
        self.assertEqual([(p["leito"], p["desde"]) for p in ficha["pacientes"]], [("09", "2026-01-01")])

    def test_sem_as_chaves_para_com_2_e_uma_frase(self):
        (self.pasta / "labs-pedido.json").write_text(json.dumps(PEDIDO), encoding="utf-8")
        r = self.rodar(RESULTADOS_USUARIO=None, RESULTADOS_SENHA=None)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("ERRO: faltam RESULTADOS_USUARIO e RESULTADOS_SENHA no ambiente", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.arquivos(), ["labs-pedido.json"])

    def test_senha_recusada_para_com_5_sem_mostrar_a_senha(self):
        (self.pasta / "labs-pedido.json").write_text(json.dumps(PEDIDO), encoding="utf-8")
        r = self.rodar(RESULTADOS_SENHA="senha-errada-456")
        self.assertEqual(r.returncode, 5, r.stderr)
        self.assertIn("ERRO: o site recusou a entrada", r.stderr)
        self.assertNotIn("senha-errada-456", r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.arquivos(), ["labs-pedido.json"])

    def test_site_fora_do_ar_para_com_5(self):
        (self.pasta / "labs-pedido.json").write_text(json.dumps(PEDIDO), encoding="utf-8")
        r = self.rodar(RESULTADOS_SITE="http://127.0.0.1:9")
        self.assertEqual(r.returncode, 5, r.stderr)
        self.assertIn("ERRO: o site não respondeu", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_sem_saber_de_quem_buscar_para_com_2_antes_de_chegar_ao_site(self):
        r = self.rodar(RESULTADOS_SITE="http://127.0.0.1:9")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("ERRO: não sei de quem buscar os exames", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
