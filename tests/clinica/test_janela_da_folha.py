"""Janela real que a folha cobre: vitais, balanço e recorte pedido."""

import pytest
from leito_minimo import leito_minimo, meta_minima

from plantao.clinica.janela_da_folha import cobertura, janela_do_balanco, janela_efetiva

FOLHA = ("07", "09", "11", "13", "15", "17", "19", "21", "23", "01", "03", "05")
DE_07_A_18 = {f"{hora:02d}": 40 for hora in range(7, 19)}


def leito_aferido(horas, **campos):
    serie = {hora: 100 for hora in horas}
    return leito_minimo(vitais={"PAS": serie, "PAM": serie, "FC": serie}, **campos)


def janelas(leito, **meta):
    vitais, _ = janela_efetiva(leito, meta_minima(**meta))
    return vitais, janela_do_balanco(leito, meta_minima(**meta), vitais)


@pytest.mark.parametrize(
    "horas", [FOLHA, ("08", "10", "12", "14", "16", "18", "20", "22", "00", "02", "04", "06")], ids=["impar", "par"]
)
def test_folha_completa_e_24_h_sem_aviso(horas):
    assert janela_efetiva(leito_aferido(horas), meta_minima(janela="24 h")) == ("24 h", [])


@pytest.mark.parametrize("escrito", ["24 h", "24h", "24 horas", "24 H", None])
def test_so_a_noite_e_alerta(escrito):  # erro de 11/10/2026
    assert janela_efetiva(leito_aferido(FOLHA[6:]), meta_minima(janela=escrito)) == (
        "19 - 05 h",
        ["ALERTA: janela pedida é 24 h, mas só há dados de 19 a 05 h (faltou o diurno): o título saiu 19 - 05 h"],
    )


def test_comeco_do_diurno_faltando_e_alerta():
    janela, avisos = janela_efetiva(leito_aferido(FOLHA[2:]), meta_minima())
    assert janela == "11 - 05 h"
    assert avisos[0].startswith("ALERTA") and "faltou o começo do diurno" in avisos[0]


@pytest.mark.parametrize(
    ("quantas", "janela", "falta"),
    [(7, "07 - 19 h", "faltou o noturno"), (8, "07 - 21 h", "faltou o fim do noturno")],
)
def test_noturno_em_curso_e_aviso_simples(quantas, janela, falta):
    ate = janela[5:7]
    assert janela_efetiva(leito_aferido(FOLHA[:quantas]), meta_minima(janela="24 h")) == (
        janela,
        [f"janela real {janela}: a folha não tem dados depois das {ate} h ({falta})"],
    )


def test_buraco_no_meio_vira_aviso():
    horas = [hora for hora in FOLHA if hora not in ("11", "13")]
    assert janela_efetiva(leito_aferido(horas), meta_minima()) == (
        "24 h",
        ["janela 24 h com aferição faltando às 11 h, 13 h"],
    )


def test_recorte_pedido_e_respeitado():
    leito = leito_aferido(FOLHA[6:], ganhos=[{"nome": "dieta", "serie": DE_07_A_18}])
    pedido = {"janela": "12 h noturno (19 - 05 h)", "recorte": "noturno"}
    assert janela_efetiva(leito, meta_minima(**pedido)) == ("12 h noturno (19 - 05 h)", [])
    assert janelas(leito, **pedido)[1] == "12 h noturno (19 - 05 h)"


def test_janela_do_leito_vale_mais_que_a_da_meta():
    assert janelas(leito_aferido(FOLHA, janela="07 - 19 h"), janela="24 h")[0] == "07 - 19 h"


def test_lista_sem_hora_avisa():
    assert janela_efetiva(leito_minimo(vitais={"PAS": [120, 110]}), meta_minima()) == (
        "24 h",
        ["séries sem hora: o motor não conferiu se a janela de 24 h está completa"],
    )


def test_agregado_nao_tem_hora_nem_aviso():
    assert janela_efetiva(leito_minimo(vitais={"PAS": {"max": 120, "min": 90}}), meta_minima()) == ("24 h", [])


def test_balanco_parcial_tem_janela_e_horas_proprias():
    leito = leito_aferido(
        FOLHA[:8], ganhos=[{"nome": "dieta", "serie": DE_07_A_18}], perdas=[{"nome": "diurese", "serie": {"09": 300}}]
    )
    assert janelas(leito, janela="24 h") == ("07 - 21 h", "07 - 19 h")
    assert cobertura(leito).balanco.duracao == 12


def test_sem_folha_de_vitais_vale_a_do_balanco():  # 05/12/2026: só veio a página do balanço
    leito = leito_minimo(ganhos=[{"nome": "dieta", "serie": {f"{hora:02d}": 55 for hora in range(7, 23)}}])
    assert janelas(leito)[1] == "07 - 23 h"


def test_balanco_sem_celula_por_hora_segue_os_vitais():
    leito = leito_aferido(FOLHA[:7], ganhos=[{"nome": "dieta", "ml": 480}])
    assert janelas(leito) == ("07 - 19 h", "07 - 19 h")


def test_balanco_completo_e_24_h():
    leito = leito_aferido(FOLHA, ganhos=[{"nome": "dieta", "serie": {str(hora): 40 for hora in range(24)}}])
    assert janelas(leito) == ("24 h", "24 h")


def test_sem_nenhuma_serie_por_hora_nao_ha_cobertura():
    vazia = cobertura(leito_minimo(vitais={"PAS": [120]}))
    assert (vazia.vitais, vazia.balanco) == (None, None)
