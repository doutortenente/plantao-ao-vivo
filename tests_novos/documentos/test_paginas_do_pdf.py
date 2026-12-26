"""Contar, ler e desenhar as páginas de um PDF."""

from pathlib import Path

import pypdfium2 as pdfium
import pytest
from docx import Document
from PIL import Image, ImageChops

from plantao.documentos.converter_para_pdf import converter_para_pdf
from plantao.documentos.paginas_do_pdf import (
    contar_paginas,
    metades_da_pagina_em_imagem,
    pagina_tem_texto,
    paginas_em_imagem,
    texto_das_paginas,
)


def _pdf_em_branco(caminho: Path, paginas: int, largura: float = 72, altura: float = 144, rotacao: int = 0) -> Path:
    with pdfium.PdfDocument.new() as pdf:
        for _ in range(paginas):
            pdf.new_page(largura, altura).set_rotation(rotacao)
        pdf.save(caminho)
    return caminho


def _pdf_de_imagem(caminho: Path, imagem: Image.Image) -> Path:
    """Página escaneada: só imagem, sem texto; 72 pontos por polegada."""
    imagem.save(caminho, resolution=72)
    return caminho


@pytest.fixture(scope="module")
def pdf_com_texto(tmp_path_factory) -> Path:
    """Três páginas: texto comprido, em branco e texto de 20 letras."""
    pasta = tmp_path_factory.mktemp("com-texto")
    documento = Document()
    documento.add_paragraph("PRESCRIÇÃO do leito, primeira linha")
    documento.add_paragraph("segunda linha").add_run().add_break()
    documento.add_page_break()
    documento.add_page_break()
    documento.add_paragraph("a" * 20)
    documento.save(str(pasta / "x.docx"))
    return converter_para_pdf([pasta / "x.docx"], pasta)[0]


def test_contar_paginas(tmp_path):
    assert contar_paginas(_pdf_em_branco(tmp_path / "x.pdf", 3)) == 3


def test_texto_de_cada_pagina_com_quebra_de_linha_simples(pdf_com_texto):
    textos = texto_das_paginas(pdf_com_texto)
    assert len(textos) == 3
    assert "PRESCRIÇÃO do leito, primeira linha\nsegunda linha" in textos[0]
    assert textos[1].strip() == ""


def test_pagina_tem_texto_so_acima_do_minimo(pdf_com_texto):
    assert [pagina_tem_texto(pdf_com_texto, n) for n in (1, 2, 3)] == [True, False, False]
    assert pagina_tem_texto(pdf_com_texto, 3, minimo=19)


@pytest.mark.parametrize("n", [0, 4])
def test_pagina_que_nao_existe_e_erro(pdf_com_texto, n):
    with pytest.raises(ValueError, match="3 página"):
        pagina_tem_texto(pdf_com_texto, n)


def test_uma_imagem_por_pagina_no_dpi_pedido_e_em_ordem(tmp_path):
    imagens = paginas_em_imagem(_pdf_em_branco(tmp_path / "folha.pdf", 10), tmp_path / "png", dpi=100)
    assert [i.name for i in imagens] == [f"folha-{n:02d}.png" for n in range(1, 11)]
    with Image.open(imagens[0]) as imagem:
        assert (imagem.size, imagem.format, imagem.mode) == ((100, 200), "PNG", "RGB")


def test_imagem_em_jpg_e_em_cinza(tmp_path):
    (imagem,) = paginas_em_imagem(_pdf_em_branco(tmp_path / "x.pdf", 1), tmp_path, formato="jpg", cinza=True)
    with Image.open(imagem) as aberta:
        assert (imagem.name, aberta.format, aberta.mode) == ("x-1.jpg", "JPEG", "L")


def test_imagens_da_versao_anterior_saem_e_as_de_outro_pdf_ficam(tmp_path):
    paginas_em_imagem(_pdf_em_branco(tmp_path / "evo.pdf", 3), tmp_path)
    paginas_em_imagem(_pdf_em_branco(tmp_path / "evo-v2.pdf", 1), tmp_path)
    paginas_em_imagem(_pdf_em_branco(tmp_path / "evo.pdf", 2), tmp_path)
    assert sorted(p.name for p in tmp_path.glob("*.png")) == ["evo-1.png", "evo-2.png", "evo-v2-1.png"]


def test_metades_cobrem_a_pagina_com_60_pixels_de_sobra_para_cada_lado_a_300_dpi(tmp_path):
    folha = Image.linear_gradient("L").resize((72, 144)).convert("RGB")
    pdf = _pdf_de_imagem(tmp_path / "folha.pdf", folha)
    (inteira,) = paginas_em_imagem(pdf, tmp_path / "inteira", dpi=300)

    cima, baixo = metades_da_pagina_em_imagem(pdf, 1, tmp_path / "metades")

    with Image.open(inteira) as pagina, Image.open(cima) as de_cima, Image.open(baixo) as de_baixo:
        assert (pagina.size, de_cima.size, de_baixo.size) == ((300, 600), (300, 360), (300, 360))
        assert not ImageChops.difference(pagina.crop((0, 0, 300, 360)), de_cima).getbbox()
        assert not ImageChops.difference(pagina.crop((0, 240, 300, 600)), de_baixo).getbbox()


def test_metades_de_pagina_girada_seguem_a_pagina_como_e_desenhada(tmp_path):
    pdf = _pdf_em_branco(tmp_path / "x.pdf", 2, largura=72, altura=144, rotacao=90)
    metades = metades_da_pagina_em_imagem(pdf, 2, tmp_path)
    assert [m.name for m in metades] == ["x-2-cima.png", "x-2-baixo.png"]
    with Image.open(metades[0]) as de_cima:
        assert de_cima.size == (600, 210)
