"""Máx - Mín, flags por limiar, Dx e suporte de O2."""

import pytest

from plantao.clinica.sinais_vitais import (
    ORDEM_VITAIS,
    em_ventilacao_mecanica,
    resumir_vital,
    suporte_em_linha_propria,
)
from plantao.contrato_do_plantao import AgregadoDoVital


@pytest.mark.parametrize(
    ("nome", "serie", "valor", "flags"),
    [
        ("PAS", [132, 110, 88], "132 - 88", ["[1x < 90]"]),
        ("PAD", [60, 49, 47], "60 - 47", ["[2x < 50]"]),
        ("PAM", [90, 64, 60], "90 - 60", ["[2x < 65]"]),
        ("FC", [112, 101, 88], "112 - 88", ["[2x > 100]"]),
        ("FR", [24, 21, 18], "24 - 18", ["[2x > 20]"]),
        ("SpO2", [96, 91, 92], "96 - 91", ["[1x < 92]"]),
        ("TAX", [38.2, "37,9", 36.4], "38,2 - 36,4", ["[2x > 37,8]"]),
        ("TAX", [36, 35.4], "36,0 - 35,4", ["[1x < 35,5]"]),
        ("Dx", [140, 212, 154], "212 / 154 / 140", ["[1x > 180]"]),
        ("Dx", [120, "< 20", 250], "250 / 120 / < 20", ["[1x > 180]", "[1x < 70]"]),
        ("PAS", {"07": [140, 132], "19": 90}, "140 - 90", []),
    ],
)
def test_maximo_minimo_e_flags(nome, serie, valor, flags):
    resumo = resumir_vital(nome, serie)
    assert (resumo.valor, resumo.flags, resumo.avisos) == (valor, flags, [])


@pytest.mark.parametrize(
    ("nome", "no_limiar"),
    [("PAS", 90), ("PAD", 50), ("PAM", 65), ("FC", 100), ("FR", 20), ("SpO2", 92), ("TAX", 35.5), ("TAX", 37.8),
     ("Dx", 180), ("Dx", 70)],
)  # fmt: skip
def test_no_limiar_exato_nao_tem_flag(nome, no_limiar):
    assert resumir_vital(nome, [no_limiar]).flags == []


def test_ilegivel_fica_fora_e_avisa_com_a_hora():
    resumo = resumir_vital("PAS", {"07": [140, 132], "09": "?", "19": 90})
    assert resumo.valor == "140 - 90"
    assert resumo.avisos == ["PAS: 1 aferição(ões) ilegível(is) fora do Máx - Mín (09 h)"]


def test_ilegivel_em_lista_avisa_sem_hora():
    resumo = resumir_vital("SpO2", [96, 91, "?"])
    assert (resumo.maximo, resumo.minimo) == ("96", "91")
    assert resumo.avisos == ["SpO2: 1 aferição(ões) ilegível(is) fora do Máx - Mín"]


def test_so_ilegivel_da_interrogacao():
    assert resumir_vital("FC", ["?"]).valor == "? - ?"
    assert resumir_vital("Dx", ["?"]).valor == "? / ?"


@pytest.mark.parametrize(
    ("nome", "agregado", "flags"),
    [
        ("TAX", {"max": 38.6, "min": 36.2, "flag": 3}, ["[3x > 37,8]"]),
        ("Dx", {"max": 160, "min": 54, "flag": 2}, ["[2x < 70]"]),
        ("TAX", {"max": 38.6, "min": 35.0, "flag": {"> 37,8": 2, "< 35,5": 1}}, ["[2x > 37,8]", "[1x < 35,5]"]),
        ("PAD", {"max": 94, "min": 71, "flag": 0}, []),
    ],
)
def test_agregado_diz_a_qual_limiar_a_contagem_se_refere(nome, agregado, flags):
    resumo = resumir_vital(nome, AgregadoDoVital(**agregado))
    assert (resumo.flags, resumo.avisos) == (flags, [])


@pytest.mark.parametrize(
    ("nome", "agregado", "aviso"),
    [
        ("PAM", {"max": 90, "min": 58}, "PAM: o agregado passa do limiar < 65 sem a contagem: conferir quantas vezes"),
        ("PAS", {"max": "?", "min": 98}, "PAS: máximo ou mínimo ilegível no agregado"),
        ("TAX", {"max": 38.6, "min": 35.0, "flag": 3},
         "TAX: flag 3x sem saber o limiar (< 35,5 ou > 37,8): fora do bloco, conferir"),
    ],
)  # fmt: skip
def test_agregado_incompleto_avisa_e_nao_inventa_flag(nome, agregado, aviso):
    resumo = resumir_vital(nome, AgregadoDoVital(**agregado))
    assert resumo.flags == []
    assert aviso in resumo.avisos


def test_agregado_com_contagem_que_o_maximo_e_o_minimo_nao_confirmam():
    resumo = resumir_vital("PAS", AgregadoDoVital(max=120, min=100, flag=2))
    assert resumo.flags == ["[2x < 90]"]
    assert resumo.avisos == ["PAS: flag 2x, mas o máx/mín não passa do limiar: conferir"]


def test_agregado_sem_um_dos_lados():
    assert resumir_vital("PAS", AgregadoDoVital(max=120)).valor == "120 - ?"
    assert resumir_vital("Dx", AgregadoDoVital(max="150", min="< 80")).valor == "150 / < 80"


def test_ordem_da_folha():
    assert ORDEM_VITAIS == ("PAS", "PAD", "PAM", "FC", "FR", "SpO2", "TAX", "Dx")


@pytest.mark.parametrize(
    ("suporte", "mecanica", "linha_propria"),
    [
        ("VM por TQT, PCV, PEEP 7, FiO2 40 %", True, True),
        ("TQT em PSV", True, True),
        ("IOT", True, True),
        ("CNAF FiO2 40 % · VNI às 11 e 17 h", False, True),
        ("TQT em BiPAP", False, True),
        ("cateter O2 2 l/min", False, False),
        ("CNAF 40 l/min", False, False),
        ("AA", False, False),
        (None, False, False),
    ],
)
def test_suporte_de_o2(suporte, mecanica, linha_propria):
    assert em_ventilacao_mecanica(suporte) is mecanica
    assert suporte_em_linha_propria(suporte) is linha_propria
