"""Os plantões reais passam no contrato."""

import pytest
from plantoes_reais.plantao_do_turno import plantao_do_turno


@pytest.mark.real
def test_plantao_real_passa_no_contrato(turno_real):
    assert plantao_do_turno(turno_real).leitos
