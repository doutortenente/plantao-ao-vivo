"""O registro das diferenças contra o entregue só tolera o que está escrito nele, uma ocorrência por entrada."""

import json
from pathlib import Path

import pytest
from plantoes_reais.diferencas_explicadas import Toleradas, linhas_diferentes, sem_explicacao


def registro(pasta: Path, *entradas: dict[str, str]) -> Path:
    arquivo = pasta / "registro.json"
    comum = {"leito": "99", "gerado": "", "entregue": "", "tipo": "entrada", "causa": "leitura da folha"}
    arquivo.write_text(json.dumps([comum | entrada for entrada in entradas]), encoding="utf-8")
    return arquivo


def test_linha_repetida_e_linha_fora_da_ordem_sao_diferenca():
    assert linhas_diferentes("99", ["a", "b"], ["a", "b", "b"]) == [("99", "entregue", "b")]
    assert linhas_diferentes("99", ["a", "b"], ["b", "a"]) == [("99", "entregue", "b"), ("99", "gerado", "b")]


def test_cada_entrada_vale_uma_ocorrencia_e_conta_uma_vez(tmp_path: Path):
    toleradas = Toleradas()
    achadas = [("99", "gerado", "BH 1"), ("99", "entregue", "BH 2"), ("99", "entregue", "BH 2")]
    arquivo = registro(tmp_path, {"gerado": "BH 1", "entregue": "BH 2"})
    assert sem_explicacao(achadas, arquivo, "ficha-cola", toleradas) == ["99 só no entregue: BH 2"]
    assert list(toleradas.resumo()) == ["ficha-cola, leito 99: 1 entrada"]


@pytest.mark.parametrize("falha", [{"tipo": "outro"}, {"causa": ""}])
def test_entrada_sem_tipo_conhecido_ou_sem_causa_nao_vale(tmp_path: Path, falha: dict[str, str]):
    with pytest.raises(AssertionError, match="sem tipo ou sem causa"):
        sem_explicacao([], registro(tmp_path, falha), "ficha-cola", Toleradas())
