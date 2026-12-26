"""Balanço: classificação do item, soma das células e conferência do rodapé."""

import pytest

from plantao.clinica.balanco_hidrico import (
    calcular_balanco,
    classificar_item,
    conferir_rodape,
    escrever_bh,
    texto_da_evacuacao,
)
from plantao.contrato_do_plantao import ConferenciaDaEnfermagem, ItemDeBalanco


def item(nome, *celulas, ml=None, serie=None):
    return ItemDeBalanco.model_validate(
        {"nome": nome} | ({"ml": ml} if ml is not None else {"serie": serie or list(celulas)})
    )


@pytest.mark.parametrize(
    ("nome", "categoria"),
    [
        ("evacuação", "perda"),  # não cai em "ev"
        ("soro EV", "ganho"),
        ("UF", "perda"),
        ("resíduo gástrico", "perda"),
        ("dieta SNE", "ganho"),
        ("diurese (SVD)", "perda"),
        ("Nora", "ganho"),
        ("CVVHDF", "perda"),
        ("lote 12", None),
    ],
)
def test_classificar_item(nome, categoria):
    assert classificar_item(nome) == categoria


def test_soma_das_celulas_e_rodape_so_confere():
    # caso de 11/10/2026: UF 70 ml/h x 4 + 80 ml/h x 8 = 920 (a folha dizia 960)
    balanco = calcular_balanco([item("dieta", ml=702.5)], [item("UF", *[70] * 4, *[80] * 8)])
    assert (balanco.total_de_ganhos, balanco.total_de_perdas, balanco.bh) == (702.5, 920, -217.5)
    assert escrever_bh(balanco.bh) == "- 217,5 ml"
    assert conferir_rodape(balanco, ConferenciaDaEnfermagem(perdas=960)) == [
        "CONFERÊNCIA — Perdas: folha diz 960, células somam 920"
    ]


def test_serie_por_hora_soma_igual():
    uf = {f"{hora:02d}": (70 if hora < 11 else 80) for hora in range(7, 19)}
    assert calcular_balanco([], [item("UF", serie=uf)]).total_de_perdas == 920


def test_milhar_em_ml():
    balanco = calcular_balanco([item("SF", serie={"07": "1.450", "09": 50}), item("dieta", ml="1.000")], [])
    assert balanco.total_de_ganhos == 2500


def test_item_do_lado_errado_e_reclassificado():
    balanco = calcular_balanco([item("diurese", ml=500)], [])
    assert (balanco.total_de_ganhos, balanco.total_de_perdas, balanco.diurese_ml) == (0, 500, 500)
    assert balanco.avisos == ["RECLASSIFICADO: 'diurese' veio como ganho, é perda — corrigido"]


def test_item_desconhecido_fica_fora_e_avisa():
    balanco = calcular_balanco([item("lote 12", ml=500)], [])
    assert balanco.total_de_ganhos == 0
    assert balanco.avisos == ["'lote 12' fora do dicionário — NÃO somado"]


def test_celula_e_volume_ilegiveis_avisam():
    balanco = calcular_balanco([item("dieta", 100, "?", "?")], [item("dreno", ml="?")])
    assert (balanco.total_de_ganhos, balanco.total_de_perdas) == (100, 0)
    assert balanco.avisos == [
        "'dieta': 2 célula(s) ilegível(is) — soma pode estar subestimada",
        "'dreno' sem volume legível — fora da conta",
    ]


@pytest.mark.parametrize(
    ("folha", "confere"), [(400, True), (400.5, True), (399.5, True), (400.6, False), (399, False)]
)
def test_tolerancia_do_rodape(folha, confere):
    balanco = calcular_balanco([item("soro EV", ml=1000)], [item("diurese", ml=600)])
    assert (conferir_rodape(balanco, ConferenciaDaEnfermagem(bh=folha)) == []) is confere


def test_rodape_em_texto_e_ilegivel():
    balanco = calcular_balanco([item("soro EV", ml=1500)], [item("diurese", ml=400)])
    assert conferir_rodape(balanco, ConferenciaDaEnfermagem(ganhos="?", diurese=400, bh="1.000")) == [
        'CONFERÊNCIA — Ganhos: rodapé ilegível ("?"), não conferido',
        "CONFERÊNCIA — BH: folha diz 1.000, células somam 1.100",
    ]
    assert conferir_rodape(balanco, None) == []


def test_diurese_evacuacao_e_outras_perdas():
    perdas = [
        item("diurese (SVD)", 300, 200),
        item("urina espontânea", ml=100),
        item("evacuação", ml=150),
        item("dreno | tórax", ml=200),
        item("resíduo gástrico", ml=50),
    ]
    balanco = calcular_balanco([], perdas)
    assert (balanco.tem_diurese, balanco.diurese_ml, balanco.evacuacao_ml) == (True, 600, 150)
    assert [(perda.nome, perda.ml) for perda in balanco.outras_perdas] == [
        ("Dreno | tórax", 200),
        ("Resíduo gástrico", 50),
    ]


def test_diurese_zero_e_diferente_de_sem_diurese():
    assert calcular_balanco([], [item("diurese", ml=0)]).tem_diurese
    assert not calcular_balanco([], [item("dreno", ml=10)]).tem_diurese


@pytest.mark.parametrize(
    ("escrito", "ml", "texto"),
    [
        ("ausente (última 30/12)", 0, "ausente (última 30/12)"),
        (None, 1200, "1.200 ml"),
        ("2x", 100, "2x, 100 ml"),
        (None, 0, ""),
    ],
)
def test_texto_da_evacuacao(escrito, ml, texto):
    assert texto_da_evacuacao(escrito, ml) == texto


@pytest.mark.parametrize(
    ("bh", "evolucao", "grade"),
    [(400, "+ 400 ml", "+400 ml"), (0, "+ 0 ml", "+0 ml"), (-1217.5, "- 1.217,5 ml", "-1.217,5 ml")],
)
def test_bh_leva_o_sinal(bh, evolucao, grade):
    assert escrever_bh(bh) == evolucao
    assert escrever_bh(bh, sinal_colado=True) == grade
