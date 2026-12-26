"""Linhas do Laboratório: gaso com 7 itens e a hora da coleta, e zeros à direita."""

import pytest

from plantao.clinica.linhas_do_laboratorio import limpar_linha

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


@pytest.mark.parametrize(
    "separador",
    ["; ", ";", ", ", ",", "/", " / ", "/ ", " · ", "·", " | ", " ", " - ", " – ", "–", ". ", " + ", "+"],
)
def test_o_resto_do_gasometro_sai_com_qualquer_separador(separador):
    itens = [
        "pH 7,31",
        "Na 126",
        "pCO2 34,5 mmHg",
        "K 3,1",
        "HCO3 20,1 mmol/L",
        "Hb 6,2",
        "Hct 19",
        "Glicose 402",
        "Lac 3",
    ]
    assert limpar_linha(f"Gaso (05/12 00:34): {separador.join(itens)}") == (
        "Gaso (05/12 00:34): pH 7,31 / pCO2 34,5 mmHg / HCO3 20,1 mmol/L / Lactato 3"
    )


def test_separadores_misturados_nao_partem_o_decimal_nem_a_unidade():
    linha = "Gaso (05/12 00:34): pH: 7,31; pO2/FiO2 270, BE -2,5/Hb total 6,2 · SatO2 91,1 %"
    assert limpar_linha(linha) == "Gaso (05/12 00:34): pH 7,31 / BE -2,5 / SatO2 91,1 %"


@pytest.mark.parametrize("separador", [" ", " - ", "–", ". ", "+"])
@pytest.mark.parametrize(
    ("escrito", "limpo"),
    [
        ("pH 7,3?", "pH 7,3?"),
        ("pH ?", "pH ?"),
        ("pH 7,31 (?)", "pH 7,31 (?)"),
        ("BE -3,2", "BE -3,2"),
        ("BE +3,2", "BE +3,2"),
        ("HCO3- 18", "HCO3 18"),
        ("Lactato 2,1 mmol/L", "Lactato 2,1 mmol/L"),
        ("Lac 18 mg/dL", "Lactato 18 mg/dL"),
        ("Lactato <0,3", "Lactato <0,3"),
        ("Lactato 4,1 => 2,0", "Lactato 4,1 => 2,0"),
        ("Lactato — => 2,0", "Lactato — => 2,0"),
        ("SatO2: 95 %", "SatO2 95 %"),
    ],
)
def test_valor_de_cada_item_sai_inteiro_com_qualquer_separador(separador, escrito, limpo):
    itens = ["Na+ 126", escrito, "K+ 3,1", "Hb 10", "Hct 30", "Glicose 100"]
    assert limpar_linha(f"Gaso (05/12 00:34): {separador.join(itens)}") == f"Gaso (05/12 00:34): {limpo}"


@pytest.mark.parametrize("escrito", ["pH não medido", "pH 7, 31", "pH 7 ,31", "HCO3 real 18", "pH **7,10**"])
def test_valor_fora_do_padrao_fica_como_veio_e_nao_e_cortado(escrito):
    assert limpar_linha(f"Gaso (05/12 00:34): {escrito} / Na 126") == f"Gaso (05/12 00:34): {escrito}"


def test_relacao_po2_fio2_nao_vira_po2():
    assert limpar_linha("Gaso (05/12 00:34): pO2/FiO2 270 pO2 80 Na 126") == "Gaso (05/12 00:34): pO2 80"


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
