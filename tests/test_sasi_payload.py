# -*- coding: utf-8 -*-
"""Skill gravar-no-banco-sasi: os exemplos seguem o contrato do banco e a conta deles é a do motor; regra de formato e
limiar ficam no BRIEFING, citado pela seção. Conversão de unidade, P/F e conferência da PAM saem de
gerador/motor/conversoes.py, e o eco vai no mesmo contrato, sem o código `custom`.

Rodar: python3 -m unittest discover -s tests -p test_sasi_payload.py
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import motor  # noqa: E402

SKILL = RAIZ / "skills" / "gravar-no-banco-sasi"


# seções de docs/BRIEFING.md que uma skill cita
SECOES_DO_BRIEFING = {"Sinais", "As doze partes", "Limiares", "O que muda a cada plantão", "Admissão", "Leitura"}


def referencia(nome):
    return (SKILL / "references" / nome).read_text(encoding="utf-8")


def secao(texto, titulo):
    """O corpo da seção `## <titulo>...`, até o próximo título de mesmo nível."""
    return re.split(r"^## ", texto.split(f"## {titulo}", 1)[1], flags=re.M)[0]


def exemplo_json(texto):
    return json.loads(re.search(r"```json\n(.*?)```", texto, re.S).group(1))


def vocabulario():
    """Códigos de `tipo` escritos na seção Vocabulário da referência do banco."""
    texto = secao(referencia("tabelas-do-banco-e-codigos-de-tipo.md"), "Vocabulário")
    return set(re.findall(r"`([a-z0-9_]+)`", texto.split("Fora do vocabulário")[0]))


class Payload(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((SKILL / "assets" / "exemplo-do-json-de-ingestao.json").read_text(encoding="utf-8"))
        self.eventos = {e["tipo"]: e for e in self.payload["eventos_clinicos"]}

    def test_cada_evento_tem_tipo_do_vocabulario(self):
        self.assertEqual(set(self.eventos) - vocabulario(), set())

    def test_dose_do_evento_e_a_do_motor(self):
        for tipo, droga in (("nor_dose", "Noradrenalina"), ("vaso_dose", "Vasopressina")):
            with self.subTest(tipo):
                bomba = next(b for b in self.payload["evolucao_snapshot"]["dvas"] if b["droga"] == droga)
                d = motor.bic.achar(droga)
                massa = bomba.get("diluicao_mg") or bomba.get("diluicao_UI")
                conc = motor.bic.concentracao(d, massa / d["mg"], volume_final_ml=bomba["diluicao_ml"])
                kg = re.search(r"(\d+) ?kg", self.eventos["nor_dose"]["source_text"]).group(1)
                dose = motor.bic.arred(motor.bic.dose(d, conc, bomba["vazao_ml_h"], float(kg)), motor.bic.casas(d))
                self.assertEqual(self.eventos[tipo]["valor_num"], float(dose))

    def test_antibiotico_leva_a_data_de_inicio(self):
        for atb in self.payload["evolucao_snapshot"]["infecto"]["atbs_ativas"]:
            self.assertNotIn("dia_terapia", atb)
            self.assertRegex(atb["data_inicio"], r"^\d{4}-\d\d-\d\d$")

    def test_exemplo_do_motor_no_skill_roda(self):
        texto = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        saida, _ = motor.build(exemplo_json(texto))
        for linha in ("PAM: 90 - 60 mmHg", "Diurese: 300 ml", "BH: - 200 ml",
                      "-- Noradrenalina: 0,06 => 0,09 mcg/kg/min"):
            self.assertIn(linha, saida)

    def test_pendencia_do_exemplo_esta_escrita_na_fonte(self):
        fonte = " ".join(e["source_text"] for e in self.payload["eventos_clinicos"]).lower()
        for p in self.payload["pendencias"]:
            self.assertIn(p["tarefa"].lower(), fonte)


class CulturaELaudo(unittest.TestCase):
    """Laudo de cultura ou de imagem, sozinho, cabe no JSON com chave própria."""

    def setUp(self):
        self.contrato = referencia("contrato-do-banco-e-do-json.md")
        self.payload = exemplo_json(secao(self.contrato, "Só cultura ou laudo de imagem"))

    def test_chaves_do_exemplo_estao_na_tabela_do_contrato(self):
        campos = set(re.findall(r"^\| `([^`]+)` \|", secao(self.contrato, "JSON `sasi-ocr-ingest/v1`"), re.M))
        self.assertEqual(set(self.payload), campos)

    def test_sem_evento_e_sem_retrato(self):
        self.assertEqual(self.payload["eventos_clinicos"], [])
        self.assertIsNone(self.payload["evolucao_snapshot"])

    def test_colunas_da_cultura_sao_as_do_banco(self):
        culturas, antibiograma = secao(referencia("tabelas-do-banco-e-codigos-de-tipo.md"), "`culturas` e").split("- `antibiograma`:")
        colunas = set(re.findall(r"`([a-z_]+)`", culturas.split("- `culturas`:")[1]))
        do_antibiograma = set(re.findall(r"`([a-z_]+)`", antibiograma))
        for c in self.payload["culturas"]:
            self.assertEqual(set(c) - {"antibiograma"} - colunas, set())
            for a in c["antibiograma"]:
                self.assertEqual(set(a) - do_antibiograma, set())
                self.assertIn(a["resultado"], ("S", "I", "R"))

    def test_quem_extrai_e_quem_grava_usa_as_mesmas_chaves(self):
        extrair = referencia("o-que-extrair-de-cada-documento.md")
        gravar = secao((SKILL / "SKILL.md").read_text(encoding="utf-8"), "Gravação")
        for chave, tipo in (("`culturas`", "`lab_cultura`"), ("`laudos_imagem`", "`laudo_imagem`")):
            with self.subTest(chave):
                self.assertIn(chave, secao(extrair, tipo))
                self.assertIn(chave, gravar)


class RegraNoBriefing(unittest.TestCase):
    def test_janela_aponta_o_limiar_sem_escrever_numero(self):
        self.assertNotRegex(secao(referencia("tabelas-do-banco-e-codigos-de-tipo.md"), "`janelas_24h`"),
                            r"(?i)(?:\b(?:acima|abaixo|maior|menor) (?:de|que)|[<>])\s*\d")

    def test_briefing_e_citado_pela_secao(self):
        for arq in sorted(SKILL.rglob("*.md")):
            texto = " ".join(arq.read_text(encoding="utf-8").split())
            for trecho in texto.split("`docs/BRIEFING.md`")[1:]:
                with self.subTest(arq.name):
                    m = re.match(r', seção "([^"]+)"', trecho)
                    self.assertIn(m and m.group(1), SECOES_DO_BRIEFING, trecho[:60])

    def test_exportacoes_apontam_os_sinais_e_nao_repetem(self):
        for nome in ("passagem-de-turno.md", "prescricao-ordenada-por-sistema.md"):
            with self.subTest(nome):
                texto = " ".join(referencia(nome).split())
                self.assertIn('`docs/BRIEFING.md`, seção "Sinais"', texto)
                self.assertNotRegex(texto, r"(?i)com vírgula|para série|entre itens")

    def test_dias_da_passagem_saem_do_motor(self):
        saida, _ = motor.build(exemplo_json(referencia("passagem-de-turno.md")))
        self.assertIn("em 3º dia de internação em UTI", saida)
        self.assertIn("Tazocin (D2, I: 30/12/25 - Atual)", saida)


class RegraEscritaOndeSeUsa(unittest.TestCase):
    """O que o agente precisa saber está no passo em que ele usa."""

    def test_impressao_e_conduta_apontam_o_briefing(self):
        ingestao = " ".join(secao((SKILL / "SKILL.md").read_text(encoding="utf-8"), "Ingestão").split())
        self.assertRegex(ingestao, r'`impressao` e `conduta`[^.]*`docs/BRIEFING\.md`, seção "As doze partes"')

    def test_qsofa_no_cabecalho_da_passagem_com_a_fonte(self):
        passagem = referencia("passagem-de-turno.md")
        modelo = re.search(r"```text\n(.*?)```", passagem, re.S).group(1)
        self.assertRegex(modelo, r"(?m)^SOFA .*\| qSOFA <n> \| Gravidade")
        self.assertRegex(passagem.replace(modelo, ""), r"(?m)^- \*\*qSOFA:\*\*.*fonte")

    def test_passagem_diz_o_formato_das_datas_do_motor(self):
        texto = " ".join(secao(referencia("passagem-de-turno.md"), "Dias pelo motor").split())
        self.assertRegex(texto, r"`meta\.data` e `admissao_uti` em `dd/mm/aaaa`")
        self.assertRegex(texto, r"`inicio` em `dd/mm/aa`")

    def test_droga_triturada_fica_sem_a_marca_da_sonda(self):
        texto = " ".join(secao(referencia("auditoria-dos-valores-extraidos.md"), "Coerência entre valores").split())
        self.assertRegex(texto, r"Sem marca[^.:]*: paracetamol, dipirona, metformina, captopril e omeprazol em comprimido")

    def test_conferir_fica_fora_do_bloco_da_prescricao(self):
        saida = secao(referencia("prescricao-ordenada-por-sistema.md"), "Saída")
        bloco = re.search(r"```text\n(.*?)```", saida, re.S).group(1)
        self.assertNotIn("CONFERIR", bloco)
        self.assertRegex(" ".join(saida.replace(bloco, "").split()), r"`CONFERIR`.*Sem nada a conferir")


def converter(dados, codigo=0):
    """O que gerador/motor/conversoes.py responde a um objeto ou ao texto JSON; com `codigo` diferente de 0, a mensagem de erro."""
    texto = dados if isinstance(dados, str) else json.dumps(dados)
    r = subprocess.run([sys.executable, str(RAIZ / "gerador" / "motor" / "conversoes.py"), "--json", texto],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != codigo:
        raise AssertionError(f"código {r.returncode}: {r.stderr[-1000:]}")
    return r.stderr if codigo else json.loads(r.stdout)


class Conversoes(unittest.TestCase):
    """A conta que a fonte pede antes do JSON sai do script, com o aviso dela."""

    def confere(self, dados, esperado, avisos=0):
        saida = converter(dados)
        self.assertEqual(len(saida.pop("warnings")), avisos)
        self.assertEqual(saida, esperado)

    def test_gotas_viram_ml_por_hora(self):
        self.confere({"gotas_min": 20}, {"ml_h": 60})
        self.confere({"microgotas_min": 21}, {"ml_h": 21})

    def test_creatinina(self):
        self.confere({"cr": "1,8"}, {"cr": 1.8})
        self.confere({"cr": 50}, {"cr": 50})
        self.confere({"cr": 150}, {"cr": 1.7}, avisos=1)
        self.confere({"cr": 45, "cr_unidade": "µmol/L"}, {"cr": 0.51}, avisos=1)
        self.confere({"cr": 60, "cr_unidade": "mg/dl"}, {"cr": 60})

    def test_plaquetas_e_leucocitos_em_milhares(self):
        self.confere({"plaq": 180}, {"plaq": 180})
        self.confere({"plaq": 180000}, {"plaq": 180})
        for valor in (1000, 5000, 10000):
            with self.subTest(valor):
                self.confere({"plaq": valor}, {"plaq": valor, "plaq_unit_ambiguous": True, "requires_review": ["plaq"]},
                             avisos=1)
        self.confere({"plaq": 8000, "plaq_unidade": "/mm3"}, {"plaq": 8})
        self.confere({"leuco": 14.5}, {"leuco": 14.5})
        self.confere({"leuco": 14500}, {"leuco": 14.5})
        self.confere({"leuco": 800, "leuco_unidade": "/µL"}, {"leuco": 0.8})
        self.confere({"leuco": 800}, {"leuco": 800, "requires_review": ["leuco"]}, avisos=1)

    def test_unidade_na_grafia_da_fonte(self):
        for campo in ("plaq", "leuco"):
            for unidade in ("/mm3", "/mm³", "/mm^3", "/ mm³", "/µL", "/μL", "/uL"):
                with self.subTest(campo=campo, unidade=unidade):
                    self.confere({campo: 180000, f"{campo}_unidade": unidade}, {campo: 180})
            for unidade in ("×10³/µL", "x10^3/uL", "x10³/mm³", "x10^3/mm3", "10^3/uL", "10³/mm³", "x103/mm3", "10*3/uL",
                            "mil/mm3", "mil/mm³", "mil/µL"):
                with self.subTest(campo=campo, unidade=unidade):
                    self.confere({campo: "7,35", f"{campo}_unidade": unidade}, {campo: 7.35})
                    self.confere({campo: "180.000", f"{campo}_unidade": unidade}, {campo: 180})
        self.assertIn("`plaq_unidade`", converter({"plaq": 180, "plaq_unidade": "10^6/mm3"}, codigo=2))

    def test_p_f_so_na_arterial_e_com_fio2(self):
        self.confere({"po2": 100, "fio2": 40, "gaso": "arterial"}, {"pf_ratio": 250})
        self.confere({"po2": 100, "fio2": "0,4", "gaso": "arterial"}, {"pf_ratio": 250})
        self.confere({"po2": 100, "gaso": "arterial"}, {"pf_ratio": None, "missing": ["fio2"]}, avisos=1)
        self.confere({"po2": 100, "fio2": 40}, {"pf_ratio": None, "missing": ["gaso"]}, avisos=1)
        self.confere({"po2": 40, "fio2": 40, "gaso": "venosa"}, {"pf_ratio": None}, avisos=1)
        self.confere({"po2": 100, "fio2": 5, "gaso": "arterial"}, {"pf_ratio": None, "requires_review": ["fio2"]},
                     avisos=1)

    def test_lactato_em_mmol(self):
        self.confere({"lactato_mg_dl": 18}, {"lactato": 2.0})

    def test_pam_conferida_pela_conta(self):
        self.confere({"pas": 120, "pad": 60, "pam": 80}, {"pam_calculada": 80})
        self.confere({"pas": 120, "pad": 60, "pam": 65}, {"pam_calculada": 80})  # 15 de diferença ainda passa
        self.confere({"pas": 120, "pad": 60, "pam": 64}, {"pam_calculada": 80, "requires_review": ["pam"]}, avisos=1)

    def test_varios_registros_na_mesma_chamada(self):
        self.assertEqual([s.get("cr") for s in converter([{"cr": 1.2}, {"cr": None}])], [1.2, None])

    def test_entrada_fora_da_forma_e_recusada(self):
        for dados, trecho in (({"creat": 1}, "creat"), ({"cr": "?"}, "cr"), ({"cr": True}, "cr"),
                              ({"cr": "1.234,5"}, "cr"), ({"cr": -1}, "cr"), ({"plaq": 9, "plaq_unidade": "g"}, "plaq_unidade"),
                              ({"gotas_min": 1, "microgotas_min": 1}, "gotas_min"), ({"gaso": "mista", "po2": 9}, "gaso")):
            with self.subTest(trecho):
                self.assertIn(f"`{trecho}`", converter(dados, codigo=2))

    def test_milhar_com_separador_e_recusado(self):
        """"180.000" seria lido como 180: com a unidade /mm3, sairia 0,18."""
        for dados, trecho in (({"plaq": "180.000", "plaq_unidade": "/mm3"}, "plaq"), ({"plaq": "180.000"}, "plaq"),
                              ({"leuco": "12.500", "leuco_unidade": "/µL"}, "leuco"), ({"leuco": "12,500"}, "leuco"),
                              ({"plaq": "1.234.000"}, "plaq"), ('{"plaq": 180.000, "plaq_unidade": "/mm3"}', "plaq"),
                              ('[{"leuco": 12.500, "leuco_unidade": "/µL"}]', "leuco")):
            with self.subTest(dados):
                erro = converter(dados, codigo=2)
                self.assertIn(f"`{trecho}`", erro)
                self.assertIn("separador de milhar", erro)
        self.assertIn("12500 (milhar) ou 12.5 (decimal)", converter({"leuco": "12,500"}, codigo=2))
        self.assertNotIn("decimal", converter({"plaq": "180.000", "plaq_unidade": "/mm3"}, codigo=2))
        self.confere({"leuco": "14,5"}, {"leuco": 14.5})
        self.confere('{"leuco": 14.52}', {"leuco": 14.52})
        self.confere({"plaq": "180000", "plaq_unidade": "/mm3"}, {"plaq": 180})
        texto = " ".join(secao(referencia("o-que-extrair-de-cada-documento.md"), "Conversões, P/F e PAM").split())
        self.assertRegex(texto, r"sem o separador de milhar: \"180\.000\" vai como `180000`")

    def test_decimal_de_tres_casas_e_lido_onde_nao_cabe_milhar(self):
        """Em ×10³/µL, ou começando por 0, o número é decimal; com /mm3 ele não combina e volta para a fonte."""
        mil = {"leuco_unidade": "×10³/µL"}
        self.confere({"leuco": "0,500", **mil}, {"leuco": 0.5})
        self.confere({"leuco": "7.350", **mil}, {"leuco": 7.35})
        self.confere({"leuco": "0,500"}, {"leuco": 0.5})
        self.confere({"plaq": "180.000", "plaq_unidade": "x10^3/uL"}, {"plaq": 180})
        erro = converter({"leuco": "0,500", "leuco_unidade": "/mm3"}, codigo=2)
        self.assertIn("confira a unidade", erro)
        self.assertNotIn("0500", erro)

    def test_valor_fora_da_grandeza_da_unidade_escrita_vai_para_revisao(self):
        """A unidade escrita decide a conta; o número que não combina com ela sai marcado e com aviso."""
        for campo, valor, unidade, sai in (("plaq", "180000", "10^3/uL", 180000), ("plaq", 1000, "×10³/µL", 1000),
                                           ("leuco", 14500, "mil/mm³", 14500), ("leuco", 1000, "×10³/µL", 1000),
                                           ("plaq", 180, "/mm3", 0.18), ("leuco", "14,5", "/µL", 0.0145)):
            with self.subTest(campo=campo, valor=valor, unidade=unidade):
                dados = {campo: valor, f"{campo}_unidade": unidade}
                self.confere(dados, {campo: sai, "requires_review": [campo]}, avisos=1)
                self.assertIn(f"{valor} não combina com a unidade {unidade}", converter(dados)["warnings"][0])
        self.confere({"plaq": 999, "plaq_unidade": "×10³/µL"}, {"plaq": 999})
        self.confere({"leuco": 180, "leuco_unidade": "×10³/µL"}, {"leuco": 180})
        self.confere({"plaq": 1000, "plaq_unidade": "/mm3"}, {"plaq": 1})
        self.confere({"leuco": 100, "leuco_unidade": "/mm3"}, {"leuco": 0.1})

    def test_creatinina_em_umol_com_milhar_e_recusada(self):
        for valor in ("1.200", "1,200"):
            with self.subTest(valor):
                self.assertIn("1200 (milhar)", converter({"cr": valor, "cr_unidade": "µmol/L"}, codigo=2))
        self.confere({"cr": "1,200"}, {"cr": 1.2})
        self.confere({"cr": "1,200", "cr_unidade": "mg/dl"}, {"cr": 1.2})

    def test_p_f_do_exemplo_e_o_do_script(self):
        payload = json.loads((SKILL / "assets" / "exemplo-do-json-de-ingestao.json").read_text(encoding="utf-8"))
        resp = payload["evolucao_snapshot"]["resp"]
        evento = next(e for e in payload["eventos_clinicos"] if e["tipo"] == "pf_ratio")
        saida = converter({"po2": resp["pao2"], "fio2": resp["vmFio2"], "gaso": "arterial"})
        self.assertEqual(saida["pf_ratio"], evento["valor_num"])

    def test_referencias_mandam_rodar_e_nao_ensinam_a_conta(self):
        for nome in ("o-que-extrair-de-cada-documento.md", "auditoria-dos-valores-extraidos.md"):
            texto = " ".join(referencia(nome).split())
            with self.subTest(nome):
                self.assertIn("gerador/motor/conversoes.py", texto)
                self.assertNotRegex(texto, r"(?i)\bdivida|multiplique|vezes 60|0,111|88,4|pO2 / FiO2|2 × PAD")
        extrair = referencia("o-que-extrair-de-cada-documento.md")
        entradas = set(exemplo_json(extrair))
        self.assertTrue(entradas)
        converter({k: v for k, v in exemplo_json(extrair).items()})  # o exemplo escrito roda


class Eco(unittest.TestCase):
    """O eco segue o contrato do banco: sem o código `custom`, gravado pelo MCP."""

    ECO = RAIZ / "skills" / "calcular-hemodinamica" / "references" / "eco-no-json-do-sasi.md"
    NOTA = RAIZ / "skills" / "interpretar-ecocardiograma" / "references" / "modelo-da-nota.md"

    def test_vocabulario_diz_que_custom_esta_fora(self):
        self.assertNotIn("custom", vocabulario())
        self.assertRegex(" ".join(secao(referencia("tabelas-do-banco-e-codigos-de-tipo.md"), "Vocabulário").split()),
                         r"`custom` está fora do vocabulário")

    def test_payload_do_eco_segue_o_contrato(self):
        payload = exemplo_json(self.ECO.read_text(encoding="utf-8"))
        contrato = referencia("contrato-do-banco-e-do-json.md")
        campos = set(re.findall(r"^\| `([^`]+)` \|", secao(contrato, "JSON `sasi-ocr-ingest/v1`"), re.M))
        self.assertEqual(set(payload) - campos, set())
        self.assertEqual({e["tipo"] for e in payload["eventos_clinicos"]} - vocabulario(), set())
        self.assertTrue(payload["laudos_imagem"])
        do_laudo = set(re.findall(r"`(\w+)`", contrato.split("`laudos_imagem` leva")[1].split(". ")[0]))
        for laudo in payload["laudos_imagem"]:
            self.assertEqual(set(laudo), do_laudo)
            for achado in laudo["achados"]:  # valor sem código: também em source.warnings
                self.assertTrue(any(achado in a for a in payload["source"]["warnings"]), achado)

    def test_exemplo_da_nota_manda_o_json_e_nao_eventos_de_eco(self):
        exemplos = " ".join((self.NOTA.parent / "casos-resolvidos.md").read_text(encoding="utf-8").split())
        self.assertNotIn("eventos de eco", exemplos)
        self.assertRegex(exemplos, r'JSON do eco para o banco[^.]*modelo-da-nota\.md`, seção "Payload do banco"')
        self.assertIn("## Payload do banco", self.NOTA.read_text(encoding="utf-8"))

    def test_campos_do_script_sao_da_saida_e_nao_do_json(self):
        """`lvot_estimado` e `pvc_fonte` dizem o que escrever no achado; o JSON do banco não tem essas chaves."""
        texto = self.ECO.read_text(encoding="utf-8")
        item = next(i for i in re.split(r"\n(?=\d\. )", secao(texto, "Como montar")) if i.startswith("2."))
        self.assertRegex(" ".join(item.split()), r"saída do script trouxer `lvot_estimado: true`.*`pvc_fonte`")
        self.assertNotRegex(json.dumps(exemplo_json(texto)), "lvot_estimado|pvc_fonte")

    def test_documentos_do_eco_gravam_pelo_mcp(self):
        for arq in (self.ECO, self.NOTA):
            with self.subTest(arq.name):
                texto = arq.read_text(encoding="utf-8")
                self.assertNotRegex(texto, r"Edge Function|\"custom\"")
                self.assertIn("MCP", texto)


if __name__ == "__main__":
    unittest.main()
