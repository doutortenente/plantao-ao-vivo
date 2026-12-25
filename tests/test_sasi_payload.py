# -*- coding: utf-8 -*-
"""Skill sasi-ingest-export: os exemplos seguem o contrato do banco e a conta deles é a do motor; regra de formato e
limiar ficam no BRIEFING, citado pela seção.

Rodar: python3 -m unittest discover -s tests -p test_sasi_payload.py
"""
import json
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import motor  # noqa: E402

SKILL = RAIZ / "skills" / "sasi-ingest-export"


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
    texto = secao(referencia("08-p0-banco-10ago.md"), "Vocabulário")
    return set(re.findall(r"`([a-z0-9_]+)`", texto.split("Fora do vocabulário")[0]))


class Payload(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((SKILL / "assets" / "payload-example.json").read_text(encoding="utf-8"))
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
        self.contrato = referencia("01-schema-eventos-clinicos.md")
        self.payload = exemplo_json(secao(self.contrato, "Só cultura ou laudo de imagem"))

    def test_chaves_do_exemplo_estao_na_tabela_do_contrato(self):
        campos = set(re.findall(r"^\| `([^`]+)` \|", secao(self.contrato, "JSON `sasi-ocr-ingest/v1`"), re.M))
        self.assertEqual(set(self.payload), campos)

    def test_sem_evento_e_sem_retrato(self):
        self.assertEqual(self.payload["eventos_clinicos"], [])
        self.assertIsNone(self.payload["evolucao_snapshot"])

    def test_colunas_da_cultura_sao_as_do_banco(self):
        culturas, antibiograma = secao(referencia("08-p0-banco-10ago.md"), "`culturas` e").split("- `antibiograma`:")
        colunas = set(re.findall(r"`([a-z_]+)`", culturas.split("- `culturas`:")[1]))
        do_antibiograma = set(re.findall(r"`([a-z_]+)`", antibiograma))
        for c in self.payload["culturas"]:
            self.assertEqual(set(c) - {"antibiograma"} - colunas, set())
            for a in c["antibiograma"]:
                self.assertEqual(set(a) - do_antibiograma, set())
                self.assertIn(a["resultado"], ("S", "I", "R"))

    def test_quem_extrai_e_quem_grava_usa_as_mesmas_chaves(self):
        extrair = referencia("02-extraction-dictionary.md")
        gravar = secao((SKILL / "SKILL.md").read_text(encoding="utf-8"), "Gravação")
        for chave, tipo in (("`culturas`", "`lab_cultura`"), ("`laudos_imagem`", "`laudo_imagem`")):
            with self.subTest(chave):
                self.assertIn(chave, secao(extrair, tipo))
                self.assertIn(chave, gravar)


class RegraNoBriefing(unittest.TestCase):
    def test_janela_aponta_o_limiar_sem_escrever_numero(self):
        self.assertNotRegex(secao(referencia("08-p0-banco-10ago.md"), "`janelas_24h`"),
                            r"(?i)(?:\b(?:acima|abaixo|maior|menor) (?:de|que)|[<>])\s*\d")

    def test_briefing_e_citado_pela_secao(self):
        for arq in sorted(SKILL.rglob("*.md")):
            texto = " ".join(arq.read_text(encoding="utf-8").split())
            for trecho in texto.split("`docs/BRIEFING.md`")[1:]:
                with self.subTest(arq.name):
                    m = re.match(r', seção "([^"]+)"', trecho)
                    self.assertIn(m and m.group(1), SECOES_DO_BRIEFING, trecho[:60])

    def test_exportacoes_apontam_os_sinais_e_nao_repetem(self):
        for nome in ("05-export-passagem-turno.md", "07-export-prescricao-ordenada.md"):
            with self.subTest(nome):
                texto = " ".join(referencia(nome).split())
                self.assertIn('`docs/BRIEFING.md`, seção "Sinais"', texto)
                self.assertNotRegex(texto, r"(?i)com vírgula|para série|entre itens")

    def test_dias_da_passagem_saem_do_motor(self):
        saida, _ = motor.build(exemplo_json(referencia("05-export-passagem-turno.md")))
        self.assertIn("em 3º dia de internação em UTI", saida)
        self.assertIn("Tazocin (D2, I: 30/12/25 - Atual)", saida)


class RegraEscritaOndeSeUsa(unittest.TestCase):
    """O que o agente precisa saber está no passo em que ele usa."""

    def test_impressao_e_conduta_apontam_o_briefing(self):
        ingestao = " ".join(secao((SKILL / "SKILL.md").read_text(encoding="utf-8"), "Ingestão").split())
        self.assertRegex(ingestao, r'`impressao` e `conduta`[^.]*`docs/BRIEFING\.md`, seção "As doze partes"')

    def test_qsofa_no_cabecalho_da_passagem_com_a_fonte(self):
        passagem = referencia("05-export-passagem-turno.md")
        modelo = re.search(r"```text\n(.*?)```", passagem, re.S).group(1)
        self.assertRegex(modelo, r"(?m)^SOFA .*\| qSOFA <n> \| Gravidade")
        self.assertRegex(passagem.replace(modelo, ""), r"(?m)^- \*\*qSOFA:\*\*.*fonte")

    def test_passagem_diz_o_formato_das_datas_do_motor(self):
        texto = " ".join(secao(referencia("05-export-passagem-turno.md"), "Dias pelo motor").split())
        self.assertRegex(texto, r"`meta\.data` e `admissao_uti` em `dd/mm/aaaa`")
        self.assertRegex(texto, r"`inicio` em `dd/mm/aa`")

    def test_droga_triturada_fica_sem_a_marca_da_sonda(self):
        texto = " ".join(secao(referencia("03-clinical-sanity-checks.md"), "Coerência entre valores").split())
        self.assertRegex(texto, r"Sem marca[^.:]*: paracetamol, dipirona, metformina, captopril e omeprazol em comprimido")

    def test_conferir_fica_fora_do_bloco_da_prescricao(self):
        saida = secao(referencia("07-export-prescricao-ordenada.md"), "Saída")
        bloco = re.search(r"```text\n(.*?)```", saida, re.S).group(1)
        self.assertNotIn("CONFERIR", bloco)
        self.assertRegex(" ".join(saida.replace(bloco, "").split()), r"`CONFERIR`.*Sem nada a conferir")


if __name__ == "__main__":
    unittest.main()
