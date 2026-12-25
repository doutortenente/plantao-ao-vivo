# -*- coding: utf-8 -*-
"""A evolução inteira do exemplo: igual ao texto de referência e, linha a linha, na forma do docs/BRIEFING.md.
Regravar o texto de referência depois de uma mudança de formato:
    ATUALIZAR_GOLDEN=1 python3 -m unittest tests/test_evolucao_completa.py
Rodar: python3 -m unittest discover -s tests"""
import json
import os
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "gerador"))
import motor  # noqa: E402

EXEMPLO = json.loads((RAIZ / "gerador" / "exemplo" / "plantao-exemplo.json").read_text(encoding="utf-8"))
GOLDEN = RAIZ / "tests" / "golden" / "evolucao-exemplo.txt"

N = r"\d+(?:\.\d{3})*(?:,\d+)?"           # 88 · 1.450 · 38,2
DATA = r"\d{2}/\d{2}/\d{2}"
SERIE = rf"{N}(?: => {N})*"
FLAG = rf"(?: \[\d+x [<>] {N}\])*"
ATB = rf"[^()+]+(?: \+ [^()+]+)* \(D\d+, I: {DATA} - Atual\)"
SITIO_E_DATA = rf"(?:[^()]+ - )?{DATA}"


def vital(nome, unidade):
    return rf"{nome}: {N} - {N} {unidade}{FLAG}"


# Cada seção: título (None = sem título) e as linhas-padrão na ordem, (expressão, mínimo, máximo).
VARIAS = 99
GRAMATICA = [
    ("cabeçalho", None, [(r"\d{2} - [^a-z]+", 1, 1), (rf"EVOLUÇÃO (?:DIURNA|NOTURNA) UTI \d+ {DATA}", 1, 1)]),
    ("abertura", None, [(r"Paciente de \d+ anos, em \d+º dia de (?:re-?)?internação em .+ por quadro de:", 1, 1),
                        (r"\d+\. .+|   => .+", 1, VARIAS)]),
    ("antecedentes", None, [(r"(?:HMA|HPMA|HAP|História da Moléstia Atual \(HMA\)|Admissão|Readmissão): .+", 0, VARIAS),
                            (r"(?:AP|Antecedentes): .+", 0, VARIAS),
                            (rf"Peso: {N} kg(?: \| Altura: {N} cm)?", 0, 1),
                            (r"(?:MUC|Medica\w+ de uso domiciliar): .+", 0, VARIAS), (r"Alergias: .+", 1, 1)]),
    ("dispositivos", "Dispositivos:", [
        (rf"{nome} - (?:Não\.|Sim \({SITIO_E_DATA}\)|Não \((?:[^()]+ - )?\d{{2}}/\d{{2}}(?:/\d{{2}})? a {DATA}\))"
         rf"(?: => .+ \({DATA}\))?", 1, 1) for nome in ("IOT", "CVC", "Cateter arterial", "SVD", "SN[EG](?:/SNG)?")]
     + [(r".+", 0, VARIAS)]),
    ("uso", "Uso:", [(r"Drogas Vasoativas: (?:Não\.|[^\d()]+)", 1, 1), (r"Sedação: (?:Não\.|[^\d()]+)", 1, 1),
                     (rf"Antibióticos: (?:Não\.|Sim - {ATB}(?: \+ {ATB})*)", 1, 1),
                     (rf"   => Prévios: .+ \({DATA} (?:a {DATA}|Apenas)\)", 0, 1),
                     (r"NPT: (?:Não|Sim)\.", 1, 1), (r"TNE: (?:Não|Sim)\.", 1, 1),
                     (rf"Hemocomponentes: .+ \({DATA}\)", 0, 1)]),
    ("exames complementares", "Exames Complementares:", [(rf"- [^:]+ \({DATA}\): .+|   => .+|[^:]+:", 1, VARIAS)]),
    ("sinais vitais e balanço", r"Sinais vitais(?: \d\d - \d\d h)? \+ balanço (?:24 h|\d\d - \d\d h):", [
        (vital("PAS", "mmHg"), 1, 1), (vital("PAD", "mmHg"), 1, 1), (vital("PAM", "mmHg"), 1, 1),
        (vital("FC", "bpm"), 1, 1), (vital("FR", "rpm"), 1, 1), (rf"SpO2: {N} - {N} %(?: \([^)]+\))?{FLAG}", 1, 1),
        (vital("TAX", "ºC"), 1, 1), (rf"Dx: {N}(?: / {N})* mg/dl{FLAG}", 1, 1), (r"Sup O2: .+", 0, 1),
        (r"Dieta: .+", 1, 1), (r"Evacuação: .+", 1, 1),
        (rf"Diurese: {N} ml(?: \| Débito urinário: {N} ml/kg/h em \d+ h(?: \[KDIGO \d pelo débito\])?)?", 1, 1),
        (rf"[^:]+: {N} ml", 0, VARIAS), (rf"BH: [+-] {N} ml", 1, 1), (r"Infusões:", 0, 1),
        (rf"-- [^:\d]+: {SERIE} (?:mcg/kg/min|mcg/min|mcg/kg/h|mg/kg/h|UI/min|ml/h)", 0, VARIAS)]),
    ("laboratório", "Laboratório:", [
        (rf"HB: {SERIE} g/dl \| HT: {SERIE} % \| PLAQ: {SERIE} /mm3", 1, 1),
        (rf"LEUCO: {SERIE} /mm3(?: \(seg {N}% / bast {N}%\))?", 1, 1),
        (rf"UR: {SERIE} mg/dl \| CR: {SERIE} mg/dl", 1, 1),
        (rf"(?:NA|K|MG|CAI|P): {N}(?: \| (?:NA|K|MG|CAI|P): {N})*", 1, 1),
        (rf"Gaso (?:arterial|venosa) \(\d{{2}}/\d{{2}} \d{{2}}:\d{{2}}\): pH {N} / pCO2 {N} / pO2 {N} / HCO3 {N} / "
         rf"BE -?{N} / SatO2 {N} / Lactato {N}", 0, VARIAS),
        (r"Outros: .+", 0, 1), (rf"CLCR \(Cockcroft-Gault\): {N} ml/min", 0, 1)]),
    ("exame físico", "Exame físico:", [(rf"- {rotulo}: .+\.", 1, 1) for rotulo in (
        "Pele e mucosas", "Sistema Nervoso Central", "Sistema CardioVascular", "Sistema Respiratório",
        "Sistema Digestório", r"MMSS \| MMII")]),
    ("eventos", "Evolução / Eventos 24 h:", [(r"[A-ZÀ-Ú].+\.", 1, VARIAS)]),
    ("impressão", "Impressão / Problemas ativos:", [(r"\d+\. [^:]+: .+\.|   => .+", 1, VARIAS)]),
    ("plano", "Plano terapêutico e Condutas:", [
        (r"\d+\. (?!Profilaxias)[^:]+:(?: .+)?|- .+[;.]|   => .+", 1, VARIAS),
        (r"\d+\. Profilaxias: TEV: .+; LAMG: .+; cabeceira \d+º\.", 1, 1)]),
]


def fora_da_forma(texto):
    """O que o texto de um leito tem de diferente da gramática: [] quando cada linha casa com a sua, na ordem."""
    blocos = [b.split("\n") for b in texto.rstrip("\n").split("\n\n")]
    if len(blocos) != len(GRAMATICA):
        return [f"{len(blocos)} blocos no texto, {len(GRAMATICA)} na forma"]
    erros = []
    for (secao, titulo, padroes), linhas in zip(GRAMATICA, blocos):
        if titulo:
            if not re.fullmatch(titulo, linhas[0]):
                erros.append(f"{secao}: título \"{linhas[0]}\"")
            linhas = linhas[1:]
        i = 0
        for padrao, minimo, maximo in padroes:
            n = 0
            while i < len(linhas) and n < maximo and re.fullmatch(padrao, linhas[i]):
                i, n = i + 1, n + 1
            if n < minimo:
                erros.append(f"{secao}: falta a linha {padrao}; está \"{linhas[i] if i < len(linhas) else ''}\"")
                break
        else:
            erros += [f"{secao}: linha fora da forma ou da ordem: \"{l}\"" for l in linhas[i:]]
    return erros


class EvolucaoCompleta(unittest.TestCase):
    maxDiff = None

    def test_exemplo_igual_ao_texto_de_referencia(self):
        texto, _ = motor.build(EXEMPLO)
        if os.environ.get("ATUALIZAR_GOLDEN") == "1":
            GOLDEN.write_text(texto, encoding="utf-8")
        self.assertEqual(texto, GOLDEN.read_text(encoding="utf-8"))

    def test_cada_linha_na_forma_da_secao_e_na_ordem(self):
        self.assertEqual(fora_da_forma(GOLDEN.read_text(encoding="utf-8")), [])

    def test_a_forma_acusa_o_que_ele_corrigiu(self):
        """As correções dele de 20/12 e 24/12, uma a uma, sobre o texto de referência."""
        certo = GOLDEN.read_text(encoding="utf-8")
        casos = {
            "cabeçalho antigo": ("99 - PACIENTE", "LEITO 99  PACIENTE"),
            "peso nos sinais vitais": ("Dieta: enteral", "Peso: 70 kg | Altura: 172 cm\nDieta: enteral"),
            "comentário na sedação": ("Sedação: Não.", "Sedação: Não. (paciente acordado)"),
            "dose do antibiótico no Uso": ("Sim - Tazocin +", "Sim - Tazocin 4,5 g EV 6/6 h (D2) +"),
            "bomba antes do BH": ("BH: + 400 ml\nInfusões:\n", "Infusões:\nBH: + 400 ml\n"),
            "diluição na bomba": ("-- Noradrenalina: 0", "-- Noradrenalina: 16 mg/250 ml, 0"),
            "eletrólitos na linha de UR e CR": ("mg/dl\nNA: 138", "mg/dl | NA: 138"),
            "gasometria sem o tipo": ("Gaso arterial (", "Gaso ("),
            "rótulo do exame físico": ("- Sistema Digestório:", "- TGI:"),
            "Profilaxias antes do fim": ("cabeceira 30º.", "cabeceira 30º.\n5. Social: visita."),
            "seção fora": ("\nExames Complementares:\n- RX de tórax (30/12/25): consolidação em base direita.\n", ""),
        }
        for caso, (de, para) in casos.items():
            with self.subTest(caso):
                self.assertIn(de, certo)
                self.assertNotEqual(fora_da_forma(certo.replace(de, para)), [])


if __name__ == "__main__":
    unittest.main()
