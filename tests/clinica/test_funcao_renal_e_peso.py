"""Peso predito, VC, Cockcroft-Gault, débito urinário, KDIGO e TRS. Valores esperados feitos à mão."""

import pytest
from leito_minimo import FICHA, leito_minimo, meta_minima

from plantao.clinica.funcao_renal_e_peso import (
    clearance_de_creatinina,
    creatinina,
    debito_urinario,
    em_terapia_renal_substitutiva,
    estagio_kdigo_pelo_debito,
    idade_e_sexo,
    imc,
    medidas,
    peso_predito,
    volume_corrente_alvo,
)

DE_07_A_18 = {f"{hora:02d}": 40 for hora in range(7, 19)}
RECORTE = {"janela": "07 - 19 h", "recorte": "07 - 19 h", "horas_balanco": 12}


# ── peso e altura ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("campos", "esperado"),
    [
        ({"peso_kg": 66, "altura_cm": 153}, (66.0, 153.0)),
        ({"peso_kg": "66,5"}, (66.5, None)),
        ({"altura_cm": 165}, (None, 165.0)),  # a altura vale mesmo sem o kg
        ({"peso_kg": "?"}, (None, None)),
        ({}, (None, None)),
    ],
)
def test_peso_e_altura_lidos_cada_um_por_si(campos, esperado):
    lidas = medidas(leito_minimo(**campos))
    assert (lidas.peso_kg, lidas.altura_cm) == esperado


@pytest.mark.parametrize(("texto", "esperado"), [("90F", (90, "F")), ("60 m", (60, "M")), ("?", (None, None))])
def test_idade_e_sexo(texto, esperado):
    assert idade_e_sexo(texto) == esperado


def test_peso_predito_e_volume_corrente():
    assert peso_predito("M", 180) == pytest.approx(75.116)  # autoteste do app calculadoras-uti
    assert peso_predito("F", 153) == pytest.approx(46.046)  # 45,5 + 0,91 x 0,6
    assert volume_corrente_alvo(46.046) == (276, 368)


def test_imc():
    assert imc(90, 153) == pytest.approx(38.447, abs=0.001)


# ── creatinina ───────────────────────────────────────────────────────────────


def test_cockcroft_gault():
    assert clearance_de_creatinina(90, "F", 66, 1.5) == pytest.approx(25.972, abs=0.001)
    assert clearance_de_creatinina(60, "M", 70, 1.0) == pytest.approx(77.778, abs=0.001)


@pytest.mark.parametrize(
    ("linhas", "atual_e_anterior"),
    [
        (["UR: 75,3 -> 84,4 mg/dl | CR: 1,4 -> 1,5 mg/dl"], (1.5, 1.4)),
        (["CR: 1,2 => 1,4 => 1,5 mg/dl"], (1.5, 1.4)),
        (["HB: 9 g/dl", "CR: 1,7 mg/dl"], (1.7, None)),
        (["Creatinina 1,2"], (None, None)),
        (["CR: 1,4 -> ? mg/dl"], (None, None)),  # a da véspera não vale como atual
        (["CR: 1,4 => < 0,2 mg/dl"], (None, None)),
        (["CR: ? -> 1,5 mg/dl"], (1.5, None)),
        ([], (None, None)),
    ],
)
def test_creatinina_do_laboratorio(linhas, atual_e_anterior):
    assert creatinina(linhas) == atual_e_anterior


# ── débito urinário ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("ml_kg_h", "horas", "estagio"),
    [
        (0.38, 12, 2),
        (0.38, 6, 1),
        (0.25, 24, 3),
        (0.25, 12, 2),
        (0.3, 24, 2),
        (0.6, 24, None),
        (0.45, 5, None),
        (0.5, 12, None),
    ],
)
def test_estagio_kdigo_pelo_debito(ml_kg_h, horas, estagio):
    assert estagio_kdigo_pelo_debito(ml_kg_h, horas) == estagio


def debito(ml, *, meta=RECORTE, janela="07 - 19 h", **campos):
    dados = {"peso_kg": 66, "perdas": [{"nome": "diurese (SVD)", "ml": ml}]} | campos
    return debito_urinario(ml, leito_minimo(**dados), meta_minima(**meta), janela)


def test_debito_no_recorte_pedido():
    calculado, avisos = debito(300)
    assert calculado.texto == "0,38 ml/kg/h em 12 h"
    assert calculado.linha == "Débito urinário: 0,38 ml/kg/h em 12 h [KDIGO 2 pelo débito]"
    assert avisos == []


def test_debito_em_24_h():
    calculado, _ = debito(300, meta={}, janela="24 h")
    assert calculado.linha == "Débito urinário: 0,19 ml/kg/h em 24 h [KDIGO 3 pelo débito]"


def test_debito_usa_as_horas_das_celulas_do_balanco():  # 28/11/2026
    calculado, _ = debito(300, meta={}, janela="24 h", ganhos=[{"nome": "dieta", "serie": DE_07_A_18}])
    assert (calculado.horas, calculado.kdigo) == (12, 2)


def test_horas_do_leito_valem_mais_que_as_da_meta():
    assert debito(300, horas_balanco=6)[0].horas == 6


def test_kdigo_segue_o_numero_mostrado():
    calculado, _ = debito(395.9)  # 395,9 / 12 / 66 = 0,4999
    assert calculado.linha == "Débito urinário: 0,50 ml/kg/h em 12 h"


def test_janela_parcial_sem_celula_por_hora_nao_calcula():
    assert debito(300, meta={}, janela="07 - 19 h") == (
        None,
        ['débito urinário em ml/kg/h não calculado: janela "07 - 19 h" sem `horas_balanco` '
         "(quantas horas o balanço cobre)"],
    )  # fmt: skip


def test_diurese_zero_nao_estadia():
    calculado, avisos = debito(0)
    assert calculado is None
    assert avisos == [
        "diurese 0 ml: confirmar se é anúria (SVD) ou diurese não quantificada (fralda); "
        "KDIGO pelo débito não calculado"
    ]


@pytest.mark.parametrize("perda", [{"serie": {"09": 300, "13": "?"}}, {"serie": [300, "?"]}, {"ml": "?"}])
def test_diurese_com_celula_ilegivel_nao_calcula(perda):
    calculado, avisos = debito(300, perdas=[{"nome": "diurese", **perda}])
    assert calculado is None
    assert avisos == [
        "débito urinário em ml/kg/h não calculado: diurese com célula ilegível (a soma sairia subestimada)"
    ]


def test_ilegivel_em_outra_perda_nao_impede_o_debito():
    perdas = [{"nome": "diurese", "ml": 300}, {"nome": "dreno", "serie": ["?"]}]
    assert debito(300, perdas=perdas)[0].kdigo == 2


def test_sem_peso_nao_ha_debito():
    assert debito(300, peso_kg="?") == (None, [])


# ── TRS ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("nome", ["UF (CVVHDF)", "UF", "hemodiálise", "Diálise"])
def test_trs_pela_perda_deixa_o_debito_sem_kdigo(nome):
    perdas = [{"nome": "diurese", "ml": 300}, {"nome": nome, "ml": 800}]
    assert em_terapia_renal_substitutiva(leito_minimo(perdas=perdas))
    assert debito(300, perdas=perdas)[0].linha == "Débito urinário: 0,38 ml/kg/h em 12 h"


def test_trs_pela_linha_da_ficha():
    com_trs = leito_minimo(ficha=FICHA | {"infusoes": [[" trs ", ["CVVHDF"]]]})
    assert em_terapia_renal_substitutiva(com_trs)
    assert not em_terapia_renal_substitutiva(leito_minimo(perdas=[{"nome": "diurese", "ml": 300}]))
