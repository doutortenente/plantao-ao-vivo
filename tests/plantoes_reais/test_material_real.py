"""Material de entrada do plantão de 19/12/2026: evolução anterior e folhas escaneadas."""

import shutil
from pathlib import Path

import pytest
from PIL import Image

from plantao.material.ler_evolucao_anterior import ler_evolucao_anterior, linhas_do_arquivo
from plantao.material.organizar_material import organizar_material

pytestmark = pytest.mark.real

INPUTS = "19-12-26-uti2-not/inputs"


def _linhas_lidas(arquivo: Path) -> dict[str, tuple[int, int, int]]:
    """Por leito, quantas linhas de exame físico, plano e laboratório."""
    leitos, _ = ler_evolucao_anterior(linhas_do_arquivo(arquivo))
    assert all(leito.nome for leito in leitos.values())
    return {
        numero: (len(leito.exame_fisico), len(leito.plano_anterior), len(leito.laboratorio_anterior))
        for numero, leito in leitos.items()
    }


def test_primeira_versao_da_evolucao_anterior(pasta_dos_plantoes_reais: Path):
    arquivo = pasta_dos_plantoes_reais / INPUTS / "19-12-26-uti2-not-evolucoes-anteriores.v1.docx"
    # leito 02: o título do exame traz altura e peso na mesma linha e não é reconhecido; vira aviso
    assert _linhas_lidas(arquivo) == {"02": (0, 0, 0), "04": (6, 0, 0), "06": (6, 0, 0), "13": (6, 0, 0)}
    _, avisos = ler_evolucao_anterior(linhas_do_arquivo(arquivo))
    assert "L02: exame físico da evolução anterior não reconhecido — copiar na mão" in avisos
    assert [aviso for aviso in avisos if "peso" in aviso] == [
        "leito 02: linha de peso não reconhecida: copiar na mão",
        "leito 13: linha de peso não reconhecida: copiar na mão",
    ]
    assert len(avisos) == 7


def test_evolucao_anterior_no_formato_do_plantao(pasta_dos_plantoes_reais: Path):
    arquivo = pasta_dos_plantoes_reais / INPUTS / "19-12-26-uti2-not-evolucoes-anteriores.docx"
    assert _linhas_lidas(arquivo) == {
        "02": (7, 12, 4),
        "03": (6, 10, 0),
        "04": (6, 13, 3),
        "06": (6, 16, 5),
        "13": (6, 18, 5),
    }
    leitos, avisos = ler_evolucao_anterior(linhas_do_arquivo(arquivo))
    assert avisos == [
        "leito 02: linha de peso não reconhecida: copiar na mão",
        "leito 03: linha de altura não reconhecida: copiar na mão",  # "Altura: 1,45 m"
        "leito 13: linha de peso não reconhecida: copiar na mão",
    ]
    assert {numero: leito.peso_kg for numero, leito in leitos.items() if leito.peso_kg} == {"03": 48}


def test_inputs_do_plantao_viram_imagens_e_inventario(pasta_dos_plantoes_reais: Path, tmp_path: Path):
    entrada, saida = tmp_path / "inputs", tmp_path / "preparo"
    shutil.copytree(pasta_dos_plantoes_reais / INPUTS, entrada)

    inventario = organizar_material(entrada, saida)

    assert [(a.tipo, a.paginas) for a in inventario.arquivos] == [
        ("prescricao", 14),
        ("controles", 8),
        ("evolucao_anterior", None),
        ("evolucao_anterior", None),
        ("admissao", 4),
    ]
    prescricao, controles = inventario.arquivos[:2]
    assert len(prescricao.saidas) == 14
    assert len([s for s in controles.saidas if not s.endswith(("-cima.png", "-baixo.png"))]) == 8
    assert len(controles.saidas) == 24
    assert [par.paginas for par in inventario.pares_de_controles] == [[1, 2], [3, 4], [5, 6], [7, 8]]
    assert "4 par(es) de folhas de controle para 5 leito(s) nas evoluções" in inventario.avisos
    for nome in (*prescricao.saidas, *controles.saidas):
        with Image.open(saida / nome) as pagina:
            escuro, claro = pagina.convert("L").getextrema()
        assert claro - escuro > 100, f"{nome} saiu em branco"
