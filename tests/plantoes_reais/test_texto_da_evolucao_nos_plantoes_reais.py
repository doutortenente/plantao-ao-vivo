"""Nos plantões reais, o texto da evolução é igual ao do gerador antigo, caractere por caractere."""

import pytest

from plantao.clinica.calcular_leito import preparar_plantao
from plantao.contrato_do_plantao import ler_plantao
from plantao.evolucao.texto_da_evolucao import texto_do_plantao


@pytest.mark.real
def test_texto_igual_ao_do_gerador_antigo(turno_real):
    preparado, _ = preparar_plantao(ler_plantao(turno_real / "plantao.json"))
    antigo = (turno_real / "referencia-gerador-antigo" / "evolucoes.txt").read_bytes().decode("utf-8")
    assert texto_do_plantao(preparado)[0] == antigo
