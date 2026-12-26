"""Leitura das células da folha e escrita das medidas."""

import pytest

from plantao.clinica.celulas_da_folha import (
    arredondar,
    celulas_da_serie,
    escrever_medida,
    horas_da_serie,
    ler_medida,
    ler_ml,
    sem_acento,
)


def test_hora_com_duas_leituras_da_duas_celulas():
    serie = {"07": [140, 132], "7h30": "?", "24": 90}
    assert celulas_da_serie(serie) == [140, 132, "?", 90]
    assert horas_da_serie(serie) == [7, 7, 0]


def test_lista_nao_tem_hora():
    assert celulas_da_serie([1, 2]) == [1, 2]
    assert horas_da_serie([1, 2]) == []


@pytest.mark.parametrize(("celula", "ml"), [("1.450", 1450.0), (50, 50.0), ("702,5", 702.5), ("?", None), (None, None)])
def test_ler_ml_com_ponto_de_milhar(celula, ml):
    assert ler_ml(celula) == ml


@pytest.mark.parametrize(
    ("texto", "valor"), [("1,4", 1.4), (" 1.7 ", 1.7), ("< 0,2", None), ("1 450", None), ("?", None)]
)
def test_ler_medida_recusa_limite_e_espaco(texto, valor):
    assert ler_medida(texto) == valor


@pytest.mark.parametrize(
    ("valor", "texto"),
    [(1450, "1.450"), (217.5, "217,5"), (0.25, "0,2"), (4.04, "4,0"), (12, "12"), (None, "?")],
)
def test_escrever_medida_inteira_sem_casa_e_quebrada_com_uma(valor, texto):
    assert escrever_medida(valor) == texto


def test_arredondar_o_meio_para_cima():
    assert arredondar(0.125, 2) == 0.13  # round() daria 0,12


def test_sem_acento_e_minusculo():
    assert sem_acento("SEDAÇÃO por Diálise") == "sedacao por dialise"
