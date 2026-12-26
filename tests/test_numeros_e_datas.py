"""Números no padrão brasileiro, datas e horas da folha de controle."""

from datetime import date
from decimal import Decimal

import pytest

from plantao.numeros_e_datas import (
    ORDEM_DAS_HORAS_DA_FOLHA,
    escrever_numero,
    hora_da_folha,
    ler_data,
    ler_numero,
)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("36,5", "36.5"),
        ("7.31", "7.31"),
        ("1.450", "1.45"),  # em vital, o ponto é decimal
        (" 1 450 ", "1450"),
        ("-5", "-5"),
        ("+5", "5"),
        ("< 20", "19.9"),  # conta como logo abaixo de 20, para a flag
        ("> 500", "500.1"),
        ("> 0", "0.1"),
        (146, "146"),
        (36.5, "36.5"),
    ],
)
def test_ler_numero_de_vital(texto, esperado):
    assert ler_numero(texto) == Decimal(esperado)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("1.450", "1450"),
        ("1.450,5", "1450.5"),
        ("-1.450", "-1450"),
        ("+1.450", "1450"),
        ("1.234.567", "1234567"),
        ("0.500", "500"),
        ("7.31", "7.31"),  # não é grupo de 3: o ponto continua decimal
        ("702,5", "702.5"),
        (1.234, "1.234"),  # número do JSON não tem ponto de milhar
    ],
)
def test_ler_numero_em_ml_com_ponto_de_milhar(texto, esperado):
    assert ler_numero(texto, ponto_e_milhar=True) == Decimal(esperado)


@pytest.mark.parametrize(
    "texto", ["?", "", "  ", "1?0", "abc", "1.450,5", "1,450.5", "nan", "inf", float("nan"), float("inf"), True, None]
)
def test_o_que_nao_e_numero_vira_none(texto):
    assert ler_numero(texto) is None


@pytest.mark.parametrize(
    ("valor", "opcoes", "esperado"),
    [
        (1450, {}, "1.450"),
        (1234567.5, {}, "1.234.567,5"),
        (7.31, {}, "7,31"),
        (4.10, {}, "4,1"),
        (4000.0, {}, "4.000"),
        (0.0323, {}, "0,03"),
        (0.125, {}, "0,13"),  # meio para cima, como a dose das bombas
        (2.675, {}, "2,67"),  # o float é 2,67499...: arredonda o valor que o computador tem, como o app
        (Decimal("4.1"), {"casas_minimas": 1}, "4,1"),
        (4, {"casas_minimas": 1}, "4,0"),
        (1.45, {"casas_minimas": 1}, "1,45"),
        (0.5, {"casas_minimas": 2}, "0,50"),
        (0.0304, {"casas_maximas": 3}, "0,03"),
        (36.04, {"casas_minimas": 1, "casas_maximas": 1}, "36,0"),
        (2.5, {"casas_maximas": 0}, "3"),
        (1450, {"milhar": False}, "1450"),
        (-217.5, {}, "-217,5"),
        (-0.001, {}, "0"),
        (None, {}, "?"),
    ],
)
def test_escrever_numero(valor, opcoes, esperado):
    assert escrever_numero(valor, **opcoes) == esperado


def test_meio_exato_vai_para_o_par_quando_pedido():
    """Vitais, balanço e débito urinário saem assim no gerador antigo; a dose das bombas, meio para cima."""
    assert escrever_numero(702.25, casas_maximas=1, meio_para_cima=False) == "702,2"
    assert escrever_numero(702.25, casas_maximas=1) == "702,3"


@pytest.mark.parametrize(
    ("texto", "referencia", "esperado"),
    [
        ("01/01/2026", None, date(2026, 1, 1)),
        ("1/1/26", None, date(2026, 1, 1)),
        (" 08/10/2026 às 10 h", None, date(2026, 10, 8)),
        ("01/01", date(2026, 1, 1), date(2026, 1, 1)),
        ("30/12", date(2026, 1, 1), date(2025, 12, 30)),  # virada do ano
        ("20/10", date(2026, 10, 19), date(2025, 10, 20)),  # nunca depois da referência
        ("30/12", None, None),
        ("31/02/2026", None, None),
        ("ontem", date(2026, 1, 1), None),
        ("", None, None),
        (None, None, None),
    ],
)
def test_ler_data(texto, referencia, esperado):
    assert ler_data(texto, referencia) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("7", 7), ("07", 7), ("7h", 7), ("7 h", 7), ("7h30", 7), ("07:30", 7), ("23", 23), ("24", 0), (7, 7)]
    + [("25", None), ("manhã", None), ("", None), ("max", None)],
)
def test_hora_da_folha(texto, esperado):
    assert hora_da_folha(texto) == esperado


def test_o_dia_da_folha_comeca_as_7_e_termina_as_6():
    assert sorted(ORDEM_DAS_HORAS_DA_FOLHA) == list(range(24))
    assert sorted([5, 23, 7, 0, 19], key=ORDEM_DAS_HORAS_DA_FOLHA.index) == [7, 19, 23, 0, 5]
