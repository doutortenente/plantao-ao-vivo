"""Os plantões reais passam no contrato."""

import pytest

from plantao.contrato_do_plantao import ler_plantao


@pytest.mark.real
def test_plantao_real_passa_no_contrato(turno_real):
    assert ler_plantao(turno_real / "plantao.json").leitos
