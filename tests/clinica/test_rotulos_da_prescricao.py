"""Rótulos SN, ACM e SUSPENSOS, escritos de qualquer jeito."""

import pytest

from plantao.clinica.rotulos_da_prescricao import ESCRITO_ACM, rotulo_padrao


@pytest.mark.parametrize(
    ("escrito", "padrao"),
    [(" sn ", "SN"), ("acm", "ACM"), ("Suspenso", "SUSPENSOS"), ("SUSPENSAS", "SUSPENSOS"), ("Neuro", "NEURO")],
)
def test_rotulo_padrao(escrito, padrao):
    assert rotulo_padrao(escrito) == padrao


@pytest.mark.parametrize(
    ("item", "acm"),
    [("Tridil EV ACM", True), ("Tridil EV a critério médico", True), ("Tridil EV", False), ("Vacmil 1 cp", False)],
)
def test_acm_escrito_no_item(item, acm):
    assert bool(ESCRITO_ACM.search(item)) is acm
