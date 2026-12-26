"""Linhas do Laboratório: gaso com 7 itens e a hora da coleta, zeros à direita e série anterior => atual."""

import pytest

from plantao.clinica.linhas_do_laboratorio import limpar_linha, montar_linhas

# ── gaso ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("escrita", "limpa"),
    [
        ("Gaso (05/12 00:34): pH 7,478 / pCO2 35,5 / pO2 56,4 / HCO3 26,5 / BE 2,8 / Lactato 1,7 / SatO2 91,1 % / "
         "pO2/FiO2 270 / Glicose 102",
         "Gaso (05/12 00:34): pH 7,478 / pCO2 35,5 / pO2 56,4 / HCO3 26,5 / BE 2,8 / SatO2 91,1 % / Lactato 1,7"),
        ("Gaso: pH 7,35 / pCO2 40 / pO2 80 / Na 126 / K 3,1 / Hb 10,6 / Hct 31 / BE-ecf -2,0 / SO2% 95 / Lac 2,1",
         "Gaso: pH 7,35 / pCO2 40 / pO2 80 / BE -2,0 / SatO2 95 / Lactato 2,1"),
        ("Gaso (05/12 00:34): pH: 7,31 / pCO2: 34 / Na: 126", "Gaso (05/12 00:34): pH 7,31 / pCO2 34"),
        ("Gasometria arterial (05/12 00:34): pH 7,31 / Na 126 / K 3,1", "Gasometria arterial (05/12 00:34): pH 7,31"),
        ("GASO (05/12 00:34): pH 7,31 / Na 126", "GASO (05/12 00:34): pH 7,31"),
    ],
)  # fmt: skip
def test_gaso_so_com_os_sete_na_ordem(escrita, limpa):
    assert limpar_linha(escrita) == limpa


@pytest.mark.parametrize("rotulo", ["Gaso (05/12 00:34):", "Gaso A (05/12 00:34):", "Gaso (?):", "Gaso (05/12 ?):"])
def test_a_hora_da_coleta_nunca_sai_do_rotulo(rotulo):
    assert limpar_linha(f"{rotulo} pH 7,31 / Na 126 / Lac 3,1") == f"{rotulo} pH 7,31 / Lactato 3,1"


@pytest.mark.parametrize(
    "linha",
    [
        "Gaso: pH 7,40 / pCO2 40 / pO2 90 / HCO3 24 / BE 0 / SatO2 97 % / Lactato 1,0",
        "Gaso: não colhida",
        "Outros: Troponina 0,010 => 0,010 ng/ml | INR 1,10",
    ],
)
def test_linha_que_fica_como_veio(linha):
    assert limpar_linha(linha) == linha


# ── zeros à direita ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("escrita", "limpa"),
    [
        ("HB: 9,70 => 9,30 g/dl | HT: 27,80 => 44,00 % | PLAQ: 318.000 => 287.000 /mm3",
         "HB: 9,7 => 9,3 g/dl | HT: 27,8 => 44 % | PLAQ: 318.000 => 287.000 /mm3"),
        ("UR: 66,0 => 70,0 mg/dl | CR: 1,00 => 1,10 mg/dl | NA: 137,0 | K: 4,0 | MG: 2,00 | CAI: 1,20",
         "UR: 66 => 70 mg/dl | CR: 1,0 => 1,1 mg/dl | NA: 137 | K: 4,0 | MG: 2,0 | CAI: 1,2"),
        ("  HB:\t9,70   g/dl ", "HB: 9,7 g/dl"),
    ],
)  # fmt: skip
def test_zeros_a_direita(escrita, limpa):
    assert limpar_linha(escrita) == limpa


# ── série anterior => atual ──────────────────────────────────────────────────


ATUAIS = {
    "HB": "10,8", "HT": "32", "PLAQ": "180.000", "LEUCO": "18.400", "SEG": "82", "BAST": "6", "UR": "72", "CR": "1,7",
    "NA": "138", "K": "4,8", "MG": "1,9", "CAI": "1,12", "pH": "7,31", "pCO2": "34", "HCO3": "17", "BE": "-8",
    "Lactato": "3,1", "GASO_COLETA": "01/01 05:40",
}  # fmt: skip


def test_serie_no_hemograma_e_na_funcao_renal_e_eletrolito_so_o_atual():
    anteriores = {"HB": "11,2", "HT": "33", "PLAQ": "210.000", "LEUCO": "16.200", "UR": "58", "CR": "1,3", "K": "4,1"}
    assert montar_linhas(ATUAIS, anteriores) == [
        "HB: 11,2 => 10,8 g/dl | HT: 33 => 32 % | PLAQ: 210.000 => 180.000 /mm3",
        "LEUCO: 16.200 => 18.400 /mm3 (seg 82 % / bast 6 %)",
        "UR: 58 => 72 mg/dl | CR: 1,3 => 1,7 mg/dl | NA: 138 | K: 4,8 | MG: 1,9 | CAI: 1,12",
        "Gaso (01/01 05:40): pH 7,31 / pCO2 34 / HCO3 17 / BE -8 / Lactato 3,1",
    ]


def test_sem_anterior_sem_seta_e_gaso_sem_coleta_com_interrogacao():
    assert montar_linhas({"UR": "72", "NA": "138", "pH": "7,31", "PCR": "< 5", "INR": "1,1"}) == [
        "UR: 72 mg/dl | NA: 138",
        "Gaso (?): pH 7,31",
        "Outros: PCR < 5 / INR 1,1",
    ]


def test_nada_lido_nenhuma_linha():
    assert montar_linhas({}) == []
