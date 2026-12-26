"""Aviso do plantão: de quem é, se é alerta e como sai escrito."""

from plantao.clinica.avisos import Aviso, alertas_primeiro, aviso_do_leito


def test_marca_de_alerta_vira_campo_e_volta_no_texto():
    aviso = aviso_do_leito("04", "ALERTA: PAM baixa")
    assert (aviso.leito, aviso.texto, aviso.e_alerta) == ("04", "PAM baixa", True)
    assert str(aviso) == "L04: ALERTA: PAM baixa"


def test_aviso_simples_e_do_plantao_inteiro():
    assert str(aviso_do_leito("04", "SpO2: 1 ilegível")) == "L04: SpO2: 1 ilegível"
    assert str(Aviso(None, "data inválida")) == "data inválida"


def test_alertas_primeiro_sem_trocar_a_ordem_do_resto():
    um, dois, alerta = Aviso("01", "um"), Aviso("02", "dois"), Aviso("03", "PAM baixa", e_alerta=True)
    assert alertas_primeiro([um, dois, alerta]) == [alerta, um, dois]
