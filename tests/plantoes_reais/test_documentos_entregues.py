"""PDF e Word do plantão de 19 e 20/12/2026, lidos como foram entregues."""

import re
from pathlib import Path

import pytest
from PIL import Image

from plantao.documentos.conferir_documentos import conferir_word
from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.paginas_do_pdf import contar_paginas, pagina_tem_texto, paginas_em_imagem, texto_das_paginas

pytestmark = pytest.mark.real

PLANTAO = "19-12-26-uti2-not"
FICHA_DO_NOTURNO = f"{PLANTAO}/outputs/19-12-26-uti2-ficha-cola-noturno.pdf"
FICHA_DO_DIURNO = f"{PLANTAO}/20-12-26-uti2-diurno/outputs/20-12-26-uti2-ficha-cola-diurno.pdf"
EVOLUCAO_DO_NOTURNO = f"{PLANTAO}/outputs/19-12-26-uti2-evolucoes-noturno.docx"
CONTROLES_DO_NOTURNO = f"{PLANTAO}/inputs/19-12-2026-uti2-not-controles.pdf"


@pytest.mark.parametrize(("ficha", "leitos"), [(FICHA_DO_NOTURNO, 4), (FICHA_DO_DIURNO, 5)])
def test_ficha_entregue_tem_uma_folha_por_leito(pasta_dos_plantoes_reais: Path, ficha: str, leitos: int):
    assert contar_paginas(pasta_dos_plantoes_reais / ficha) == leitos


def test_cada_folha_da_ficha_traz_leito_e_prescricao(pasta_dos_plantoes_reais: Path):
    for texto in texto_das_paginas(pasta_dos_plantoes_reais / FICHA_DO_NOTURNO):
        assert "LEITO" in texto
        assert "PRESCRIÇÃO" in texto


def test_controles_escaneados_nao_tem_texto_e_viram_imagem(pasta_dos_plantoes_reais: Path, tmp_path: Path):
    controles = pasta_dos_plantoes_reais / CONTROLES_DO_NOTURNO
    assert not any(pagina_tem_texto(controles, n) for n in range(1, contar_paginas(controles) + 1))
    imagens = paginas_em_imagem(controles, tmp_path)
    assert len(imagens) == 8
    with Image.open(imagens[0]) as folha:
        escuro, claro = folha.convert("L").getextrema()
    assert claro - escuro > 100  # a folha foi desenhada, não saiu em branco


def test_evolucao_entregue_passa_na_conferencia(pasta_dos_plantoes_reais: Path):
    assert conferir_word(pasta_dos_plantoes_reais / EVOLUCAO_DO_NOTURNO, evolucao=True) == []


def test_evolucao_entregue_vira_pdf_com_texto(pasta_dos_plantoes_reais: Path, tmp_path: Path):
    (pdf,) = converter_para_pdf([pasta_dos_plantoes_reais / EVOLUCAO_DO_NOTURNO], tmp_path)
    assert pdf == tmp_path / "19-12-26-uti2-evolucoes-noturno.pdf"
    texto = "\n".join(texto_das_paginas(pdf))
    assert re.findall(r"^LEITO (\d+)", texto, re.MULTILINE) == ["02", "04", "06", "13"]
