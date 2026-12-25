# -*- coding: utf-8 -*-
"""Laboratório seriado de 72 h da ficha-cola (22/11/2026). Rodar: python3 -m unittest discover -s tests"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import labs_72h as L  # noqa: E402


def laudo(coleta, **valores):
    nomes = {"HB": "HEMOGLOBINA", "PLAQ": "PLAQUETAS", "UR": "UREIA", "CR": "CREATININA", "NA": "SODIO",
             "K": "POTASSIO", "CA": "CALCIO", "CAI": "CALCIO IONICO"}
    linhas = [f"               {nomes[k]}                          {v} mg/dL" for k, v in valores.items()]
    return "\n".join(linhas + [f"               Data da Coleta: {coleta}          Resultado liberado em: {coleta}"])


class Serie72h(unittest.TestCase):
    def setUp(self):
        # largura fixa por caractere: o teste não depende da fonte instalada (o CI pode não ter a Liberation)
        self._larg = L.largura_cm
        L.largura_cm = lambda txt, pt=10: len(txt) * 0.14
        self.addCleanup(setattr, L, "largura_cm", self._larg)
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        arquivos = {
            "03-teste-labs-19-11-26.txt": laudo("19/11/2026 00:05:00", HB="10,10", UR="120,0"),
            "03-teste-labs-20-11-26.txt": laudo("20/11/2026 00:05:00", HB="9,60", PLAQ="248.000", UR="135,3",
                                               CR="1,2", NA="163,2"),
            "03-teste-labs-21-11-26.txt": laudo("21/11/2026 00:05:00", HB="7,80", PLAQ="237.000", UR="133,9",
                                               CR="1,4", NA="163,0"),
            "03-teste-labs-22-11-26.txt": laudo("22/11/2026 00:03:00", HB="8,30", PLAQ="247.000", UR="143,1",
                                               CR="1,1"),
            "03-teste-gaso-22-11-26.txt": laudo("22/11/2026 05:00:00", HB="6,1", NA="150"),
            "07-teste-labs-21-11-26.txt": laudo("21/11/2026 10:27:00", CA="8,8", CAI="0,96"),
            "07-teste-labs2-21-11-26.txt": laudo("21/11/2026 18:52:00", CA="8,9", CAI="0,98"),
        }
        for nome, txt in arquivos.items():
            (d / nome).write_text(txt, encoding="utf-8")
        self.por_leito, self.avisos = L.ler(sorted(d.iterdir()))

    def tearDown(self):
        self.tmp.cleanup()

    def test_tres_dias_ate_a_ultima_coleta(self):
        b = L.bloco(self.por_leito["03"], ate=date(2026, 11, 22))
        self.assertEqual(b["lab_titulo"], "LABORATÓRIO 20/11 => 21/11 => 22/11")
        self.assertIn("Hb 9,6 => 7,8 => 8,3 | Plaq 248 => 237 => 247 mil", b["lab"])
        self.assertIn("Ur 135,3 => 133,9 => 143,1 | Cr 1,2 => 1,4 => 1,1", b["lab"])

    def test_gasometria_nao_da_hb_nem_na(self):  # 05/12/2026: da gaso, só os 7 da linha Gaso do BRIEFING
        b = L.bloco(self.por_leito["03"], ate=date(2026, 11, 22))
        self.assertFalse(any("6,1" in l for l in b["lab"]), b["lab"])  # Hb da gaso não substitui a do hemograma
        self.assertTrue(any(l.startswith("Na 163,2 => 163 => —") for l in b["lab"]), b["lab"])  # Na só na gaso: —

    def test_dia_sem_coleta_na_janela_aparece_no_titulo(self):
        b = L.bloco(self.por_leito["07"], ate=date(2026, 11, 22))
        self.assertEqual(b["lab_titulo"], "LABORATÓRIO 21/11 (22/11 sem coleta)")
        self.assertIn("Ca 8,9 | CaI 0,98", b["lab"])  # vale a última coleta do dia

    def test_por_coleta_mostra_as_horas(self):
        b = L.bloco(self.por_leito["07"], por_coleta=True, ate=date(2026, 11, 22))
        self.assertEqual(b["lab"][0], "Coletas 21/11 10 h · 21/11 18 h")
        self.assertIn("Ca 8,8 => 8,9 | CaI 0,96 => 0,98", b["lab"])

    def test_buraco_mantem_a_serie_alinhada_com_as_datas(self):
        self.assertEqual(L.serie([(1, {}), (2, {"P": "5,6"}), (3, {"P": "5,2"})], "P"), "— => 5,6 => 5,2")

    def test_numeros(self):
        self.assertEqual(L._valor("HB", "9,00"), "9,0")
        self.assertEqual(L._valor("NA", "138,0"), "138")
        self.assertEqual(L._valor("pH", "7,297"), "7,30")
        self.assertEqual(L._valor("PLAQ", "205.000"), "205")
        self.assertEqual(L._valor("CAI", "1,00"), "1,00")


class ColetasDoMesmoMinuto(unittest.TestCase):
    """pontos() com por_coleta: grupos do mesmo minuto num ponto só, salvo sigla repetida com valor diferente."""

    QUANDO = datetime(2030, 1, 10)

    def pontos(self, *grupos, nomes=None):
        coletas = [(self.QUANDO, v, n) for v, n in zip(grupos, nomes or "ABCDEF")]
        pts = L.pontos(coletas, por_coleta=True)
        self.assertEqual({q for q, _ in pts}, {self.QUANDO})
        return [v for _, v in pts]

    def test_sem_sigla_repetida_e_um_ponto(self):
        self.assertEqual(self.pontos({"HB": "1"}, {"UR": "2"}, {"CR": "3"}), [{"HB": "1", "UR": "2", "CR": "3"}])

    def test_sigla_repetida_com_o_mesmo_valor_e_um_ponto(self):
        self.assertEqual(self.pontos({"K": "1", "UR": "2"}, {"K": "1", "CR": "3"}), [{"K": "1", "UR": "2", "CR": "3"}])

    def test_valor_igual_na_ficha_e_um_ponto(self):  # "1,50" e "1,5" saem os dois "1,5"
        self.assertEqual(len(self.pontos({"HB": "1,50"}, {"HB": "1,5"})), 1)

    def test_valor_diferente_abre_outro_ponto_na_ordem_de_chegada(self):
        self.assertEqual(self.pontos({"K": "2"}, {"K": "1"}, {"K": "3"}), [{"K": "2"}, {"K": "1"}, {"K": "3"}])

    def test_gasometria_tambem_segue_a_ordem_de_chegada(self):
        self.assertEqual(self.pontos({"Lactato": "2"}, {"Lactato": "1"}, nomes=["LACTATO", "GASOMETRIA"]),
                         [{"Lactato": "2"}, {"Lactato": "1"}])

    def test_cada_grupo_entra_no_primeiro_ponto_em_que_cabe(self):
        self.assertEqual(self.pontos({"K": "1"}, {"K": "2"}, {"UR": "3"}, {"UR": "4"}),
                         [{"K": "1", "UR": "3"}, {"K": "2", "UR": "4"}])

    def test_valor_que_chegou_depois_nao_volta_para_ponto_anterior(self):
        grupos = {"CAI": "1"}, {"CAI": "2", "K": "3"}, {"K": "4"}
        self.assertEqual(self.pontos(*grupos), list(grupos))

    def test_valor_que_volta_ao_primeiro_abre_o_terceiro_ponto(self):
        self.assertEqual(self.pontos({"K": "1"}, {"K": "2"}, {"K": "1"}), [{"K": "1"}, {"K": "2"}, {"K": "1"}])

    def test_laudos_sem_data_da_coleta_mostram_os_dois_valores(self):  # hora 00:00, pelo dd-mm-aa do nome
        with tempfile.TemporaryDirectory() as tmp:
            for nome, valor in (("labs", "3,0"), ("labs2", "5,9")):
                texto = laudo("", K=valor).split("Data da Coleta")[0]
                (Path(tmp) / f"03-teste-{nome}-10-01-30.txt").write_text(texto, encoding="utf-8")
            por_leito, avisos = L.ler(sorted(Path(tmp).iterdir()))
        self.assertEqual(avisos, [])
        self.assertEqual(L.bloco(por_leito["03"], por_coleta=True)["lab"],
                         ["Coletas 10/01 00 h · 10/01 00 h", "K 3,0 => 5,9"])


class ValoresDoNavegador(unittest.TestCase):
    """--valores: o JSON do painel da skill ler-exames-pelo-chrome (PlantaoExames.json()), sem PDF (29/11/2026)."""

    def setUp(self):
        self._larg = L.largura_cm
        L.largura_cm = lambda txt, pt=10: len(txt) * 0.14
        self.addCleanup(setattr, L, "largura_cm", self._larg)
        v = lambda dia, hora, sigla, valor, grupo: [f"2030-01-{dia}T{hora}:00.000Z", sigla, valor, grupo]  # hora UTC
        self.dados = {"referencia": "2030-01-10T15:00:00.000Z", "pacientes": [{
            "leito": "09", "nome": "PACIENTE FICTICIO DA SILVA", "laboratorio": [], "avisos": [], "valores": [
                v("08", "03:00", "HB", "9,60", "HEMOGRAMA"), v("08", "03:00", "PLAQ", "248.000", "HEMOGRAMA"),
                v("08", "03:00", "UR", "135,3", "UREIA"), v("08", "03:00", "CR", "1,2", "CREATININA"),
                v("09", "03:00", "HB", "7,80", "HEMOGRAMA"), v("09", "03:00", "PLAQ", "237.000", "HEMOGRAMA"),
                v("09", "03:00", "UR", "133,9", "UREIA"), v("09", "03:00", "CR", "1,4", "CREATININA"),
                v("10", "03:20", "HB", "8,30", "HEMOGRAMA"), v("10", "03:20", "PLAQ", "247.000", "HEMOGRAMA"),
                v("10", "03:20", "UR", "143,1", "UREIA"), v("10", "03:20", "CR", "1,1", "CREATININA"),
                v("10", "03:20", "NA", "139,0", "SÓDIO"), v("10", "08:00", "NA", "150", "GASOMETRIA STAT"),
                v("10", "03:20", "CA", "8,9", "CÁLCIO"), v("10", "08:00", "pH", "7,297", "GASOMETRIA STAT"),
            ]}]}

    def test_serie_de_72h_igual_a_dos_laudos(self):
        por_leito, avisos = L.ler_valores(self.dados)
        self.assertEqual(avisos, [])
        b = L.bloco(por_leito["09"], ate=date(2030, 1, 10))
        self.assertEqual(b["lab_titulo"], "LABORATÓRIO 08/01 => 09/01 => 10/01")
        self.assertIn("Hb 9,6 => 7,8 => 8,3 | Plaq 248 => 237 => 247 mil", b["lab"])
        self.assertIn("Ur 135,3 => 133,9 => 143,1 | Cr 1,2 => 1,4 => 1,1", b["lab"])
        self.assertTrue(any(l.startswith("pH — => — => 7,30") for l in b["lab"]), b["lab"])

    def test_gasometria_nao_vence_o_laboratorio_central_no_mesmo_dia(self):
        b = L.bloco(L.ler_valores(self.dados)[0]["09"], ate=date(2030, 1, 10))
        self.assertTrue(any(l.startswith("Na — => — => 139") for l in b["lab"]), b["lab"])

    def test_na_so_da_gasometria_nao_entra(self):
        self.dados["pacientes"][0]["valores"] = [x for x in self.dados["pacientes"][0]["valores"] if x[3] != "SÓDIO"]
        b = L.bloco(L.ler_valores(self.dados)[0]["09"], ate=date(2030, 1, 10))
        self.assertFalse(any(l.startswith("Na") for l in b["lab"]), b["lab"])

    def test_coleta_vira_dia_de_brasilia(self):
        self.dados["pacientes"][0]["valores"] = [["2030-01-10T02:30:00.000Z", "K", "4,1", "POTASSIO"]]  # 09/01 23:30
        (quando, valores, _), = L.ler_valores(self.dados)[0]["09"]
        self.assertEqual((quando.day, quando.hour, valores), (9, 23, {"K": "4,1"}))

    def test_por_coleta_junta_os_grupos_colhidos_na_mesma_hora(self):
        b = L.bloco(L.ler_valores(self.dados)[0]["09"], por_coleta=True)
        self.assertEqual(b["lab"][0], "Coletas 08/01 00 h · 09/01 00 h · 10/01 00 h · 10/01 05 h")
        linhas = " | ".join(b["lab"]).split(" | ")
        self.assertIn("Ur 135,3 => 133,9 => 143,1 => —", linhas)
        self.assertIn("Cr 1,2 => 1,4 => 1,1 => —", linhas)

    def test_blocos_a_segundos_de_distancia_sao_uma_coleta(self):  # a resposta do n8n só traz "dd/mm hh:mm"
        self.dados["pacientes"][0]["valores"] = [["2030-01-10T03:20:00.000Z", "UR", "143,1", "UREIA"],
                                                 ["2030-01-10T03:20:07.000Z", "CR", "1,1", "CREATININA"]]
        b = L.bloco(L.ler_valores(self.dados)[0]["09"], por_coleta=True)
        self.assertEqual(b["lab"], ["Coletas 10/01 00 h", "Ur 143,1 | Cr 1,1"])

    def test_navegador_manda_so_as_siglas_da_serie(self):  # n8n/exames/navegador.js, SIGLAS_72H = ORDEM daqui
        js = (RAIZ / "n8n" / "exames" / "navegador.js").read_text(encoding="utf-8")
        siglas = set(re.findall(r"'([^']+)'", re.search(r"SIGLAS_72H = new Set\(\[([^\]]*)\]\)", js).group(1)))
        self.assertEqual(siglas, {s for s, _ in L.ORDEM})

    def test_paciente_sem_leito_e_linha_quebrada_viram_aviso(self):
        self.dados["pacientes"].append({"leito": "", "nome": "SEM LEITO", "valores": [["2030-01-10T03:00:00.000Z", "K", "4", "K"]]})
        self.dados["pacientes"][0]["valores"].append(["ontem", "K", "4,0", "POTASSIO"])
        por_leito, avisos = L.ler_valores(self.dados)
        self.assertEqual(list(por_leito), ["09"])
        self.assertEqual(len(avisos), 2, avisos)


# o mesmo laudo lido uma vez, nas duas saídas do código: PlantaoExames.json() (o painel) e a resposta do n8n
# (montarResposta, que é o que NAV.ler devolve, sem o `valores` que só o navegador junta)
DUAS_SAIDAS = r"""
const fs = require('node:fs');
const NAV = require('./n8n/exames/navegador.js');
const base = fs.readFileSync('tests/fixtures/laudo-n8n-ficticio.txt', 'utf8');
const simples = (coleta, ...blocos) => ['Instituto de Biomedicina do ABC', 'Paciente: PACIENTE FICTÍCIO DA SILVA', 'RESULTADO'].concat(
  ...blocos.map(([nome, valor, un]) => [nome + ' ' + valor, un, 'Material de Coleta : Sangue', 'Data da Coleta: ' + coleta + ' Resultado liberado em: ' + coleta])).join('\n');
const lista = (coleta, titulo, ...itens) => [titulo, ...itens, 'Data da Coleta: ' + coleta].join('\n');
const COAG = 'TEMPO DE TROMBOPLASTINA PARCIAL';
const laudos = [
  ['2030-01-10T03:20:00Z', base],
  ['2030-01-08T03:20:00Z', base.replaceAll('10/01/2030', '08/01/2030').replaceAll('09/01/2030', '07/01/2030').replace('250.000', '248.000')],
  ['2030-01-09T03:20:00Z', simples('09/01/2030 00:20:00', ['CÁLCIO', '8,9', 'mg/dL'], ['ALBUMINA', '3,1', 'g/dL'], ['SÓDIO', '139,0', 'mmol/L'])],
  ['2030-01-10T03:20:00Z', simples('10/01/2030 00:20:07', ['CÁLCIO TOTAL', '9,2', 'mg/dL'], ['CÁLCIO IÔNICO', '1,12', 'mmol/L'])],
  ['2030-01-09T12:00:00Z', lista('09/01/2030 09:15:00', COAG, 'Parcial Ativado : 51,00', 'Relação : 1,8')],
  ['2030-01-10T03:20:00Z', lista('10/01/2030 00:20:00', COAG, 'Tempo de Tromboplastina Parcial Ativado : 54,30')],
  ['2030-01-09T03:00:00Z', lista('09/01/2030', 'GASOMETRIA ARTERIAL', 'pH : 7,40', 'pCO2 : 41,0')],
  ['2030-01-02T07:00:00Z', simples('02/01/2030 04:00:00', ['UREIA', '35,0', 'mg/dL'])],
].map(([coleta, texto], i) => ({ id: 21 + i, coleta, texto }));
const incl = '2030-01-10T09:00:00.000Z';
const doc = (l) => ({ id_doc: l.id, nm_doc_titulo: 'RE: 0000000000' + l.id + ' - PACIENTE FICTICIO DA SILVA',
  dt_doc_real: '/Date(' + Date.parse(l.coleta) + ')/', dt_doc_incl: '/Date(' + Date.parse(incl) + ')/' });
const ref = '2030-01-10T15:00:00.000Z';
NAV.ler({ pacientes: [{ leito: '9', nome: 'PACIENTE FICTICIO DA SILVA', desde: '2030-01-01' }], referencia: ref }, {
  agora: ref, post: async () => JSON.stringify({ total_pages: 1, lista_docs: laudos.map(doc) }),
  cache: new Map(laudos.map((l) => [l.id + '|' + incl, l.texto])),
  leitor: require('./n8n/exames/ler_laudo.js'), montar: require('./n8n/exames/montar_resposta.js'),
}).then((R) => {
  const painel = JSON.parse(NAV.json(R));
  for (const p of R.pacientes) delete p.valores;
  console.log(JSON.stringify({ painel, n8n: R }));
});
"""


class RespostaDoN8n(unittest.TestCase):
    """--valores com a resposta do fluxo n8n: a série sai do campo `exames` de montar_resposta.js."""

    def setUp(self):
        exame = lambda nome, sigla, serie: {"nome": nome, "sigla": sigla, "unidade": "", "referencia": "", "serie": serie}
        self.exame = exame
        self.paciente = {"leito": "09", "nome": "PACIENTE FICTICIO DA SILVA", "laboratorio": [], "avisos": [], "exames": [
            exame("Hemoglobina (HEMOGRAMA)", "HB", "9,60 (31/12 00:20) | 8,30 (01/01 00:20)")]}
        self.dados = {"referencia": "2030-01-01T15:00:00.000Z", "pacientes": [self.paciente]}

    def coletas(self):
        por_leito, avisos = L.ler_valores(self.dados)
        return [(f"{q:%d/%m/%Y %H:%M}", v, g) for q, v, g in por_leito.get("09", [])], avisos

    @unittest.skipUnless(shutil.which("node"), "node não instalado")
    def test_mesma_serie_do_json_do_painel(self):
        r = subprocess.run(["node", "-e", DUAS_SAIDAS], capture_output=True, text=True, timeout=60, cwd=RAIZ)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        saidas = json.loads(r.stdout)
        self.assertNotIn("valores", saidas["n8n"]["pacientes"][0])
        do_painel, do_n8n = L.ler_valores(saidas["painel"]), L.ler_valores(saidas["n8n"])
        self.assertEqual(do_n8n, do_painel)
        self.assertEqual(do_n8n[1], [])
        for por_coleta in (False, True):
            with self.subTest(por_coleta=por_coleta):
                self.assertEqual(L.bloco(do_n8n[0]["09"], por_coleta), L.bloco(do_painel[0]["09"], por_coleta))
        b = L.bloco(do_n8n[0]["09"])
        self.assertEqual(b["lab_titulo"], "LABORATÓRIO 08/01 => 09/01 => 10/01")
        linhas = " | ".join(b["lab"]).split(" | ")
        for item in ("Plaq 248 => — => 250 mil", "Ca — => 8,9 => 9,2", "CaI — => — => 1,12", "Alb — => 3,1 => —",
                     "Na — => 139 => —", "TTPA — => 51 => 54,3", "pH 7,46 => 7,40 => 7,46"):
            with self.subTest(item):
                self.assertIn(item, linhas)

    def test_o_ano_sai_da_referencia_na_virada(self):
        self.assertEqual(self.coletas(), ([("31/12/2029 00:20", {"HB": "9,60"}, "HEMOGRAMA"),
                                           ("01/01/2030 00:20", {"HB": "8,30"}, "HEMOGRAMA")], []))

    def test_so_a_janela_de_valores_do_painel(self):
        js = (RAIZ / "n8n" / "exames" / "navegador.js").read_text(encoding="utf-8")
        self.assertEqual(L.DIAS_VALORES, int(re.search(r"DIAS_VALORES = (\d+)", js).group(1)))
        self.paciente["exames"] = [self.exame("CREATININA", "CR", "1,1 (20/12 00:20) | 1,2 (27/12 00:20)")]
        self.assertEqual(self.coletas(), ([], []))
        # internação de mais de um ano: 31/12 e 01/01 de 2028/2029 vêm antes, na mesma série
        self.paciente["exames"] = [self.exame("CREATININA", "CR",
                                              "1,1 (31/12 00:20) | 1,2 (01/01 00:20) | 1,3 (31/12 00:20) | 1,4 (01/01 00:20)")]
        self.assertEqual([(q, v["CR"]) for q, v, _ in self.coletas()[0]],
                         [("31/12/2029 00:20", "1,3"), ("01/01/2030 00:20", "1,4")])

    def test_so_as_siglas_da_serie_e_calcio_e_albumina_pelo_nome(self):
        js = (RAIZ / "n8n" / "exames" / "navegador.js").read_text(encoding="utf-8")
        tabela = re.search(r"SIGLA_FICHA = \{([^}]*)\}", js).group(1)
        self.assertEqual(L.SIGLA_FICHA, dict(re.findall(r"(\w+): '(\w+)'", tabela)))
        serie = "1 (01/01 00:20)"
        self.paciente["exames"] = [self.exame(n, s, serie) for n, s in (
            ("Hematócrito (HEMOGRAMA)", "HT"), ("CÁLCIO", ""), ("ALBUMINA", ""), ("CÁLCIO [máquina]", ""),
            ("Albumina (URINA 24 H)", ""), ("pO2 (GASOMETRIA STAT)", "pO2"), ("K (GASOMETRIA STAT)", "K"))]
        siglas = {s for _, v, _ in self.coletas()[0] for s in v}
        self.assertEqual(siglas, {"CA", "ALB"})

    def test_mesmo_exame_repetido_na_coleta_fica_o_primeiro(self):
        self.paciente["exames"] = [self.exame("pH (GASOMETRIA ARTERIAL)", "pH", "7,40 (01/01 00:00) | 7,10 (01/01 00:00)")]
        self.assertEqual(self.coletas()[0], [("01/01/2030 00:00", {"pH": "7,40"}, "GASOMETRIA ARTERIAL")])

    def test_serie_fora_da_forma_e_resposta_sem_referencia_viram_aviso(self):
        self.paciente["exames"].append(self.exame("CREATININA", "CR", "1,2 (ontem)"))
        coletas, avisos = self.coletas()
        self.assertEqual([len(coletas), len(avisos)], [2, 1])
        self.assertIn("1,2 (ontem)", avisos[0])
        sem = deepcopy(self.dados)
        del sem["referencia"]
        por_leito, avisos = L.ler_valores(sem)
        self.assertEqual([por_leito, len(avisos)], [{}, 1])
        self.assertIn("referencia", avisos[0])

    def test_arquivo_sem_pacientes_vira_aviso(self):
        """O corpo de erro do n8n (HTTP 500) gravado no lugar da resposta."""
        for dados in ({"message": "Error"}, {"pacientes": []}, {"pacientes": None}, [], None):
            with self.subTest(dados=dados):
                por_leito, avisos = L.ler_valores(dados)
                self.assertEqual([por_leito, len(avisos)], [{}, 1])
                self.assertIn("`pacientes`", avisos[0])
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "labs-site.json"
            arquivo.write_text('{"message":"Error"}', encoding="utf-8")
            r = subprocess.run([sys.executable, "gerador/labs_72h.py", "--valores", str(arquivo), "--json"],
                               capture_output=True, text=True, timeout=60, cwd=RAIZ)
        self.assertEqual(json.loads(r.stdout), {})
        self.assertIn("aviso: ", r.stderr)
        self.assertIn('{"message": "Error"}', r.stderr)


if __name__ == "__main__":
    unittest.main()


class Largura(unittest.TestCase):
    def test_medida_proxima_da_times(self):  # com a fonte ou na estimativa, "Hb … | Plaq …" cabe na coluna
        self.assertLess(L.largura_cm("Hb 9,6 => 7,8 => 8,3   |   Plaq 248 => 237 => 247 mil"), L.LARGURA_CM)
